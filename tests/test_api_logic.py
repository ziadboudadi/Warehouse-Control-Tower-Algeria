"""API logic that needs neither FastAPI nor a database: key check, settings, JSON safety, table mapping, services."""
import io
import json

import numpy as np
import openpyxl
import pandas as pd
import pytest

import batching as bt
import features as ft
from api import frames, services
from api.security import verify_key
from api.serialize import to_jsonable
from api.settings import Settings
from api_helpers import make_lines, make_master, make_orders

Y_LOW, Y_HIGH = 5.5, 105.0


def safe(obj):
    """Fails if the payload is not strict JSON (NaN or numpy objects would raise)."""
    return json.loads(json.dumps(obj, allow_nan=False))


# ---- security and settings -------------------------------------------------
def test_verify_key_accepts_only_exact_keys():
    keys = ("alpha-key-0123456789", "beta-key-0123456789")
    assert verify_key("alpha-key-0123456789", keys) and verify_key("beta-key-0123456789", keys)
    for bad in ("alpha-key-012345678", "ALPHA-KEY-0123456789", "", None, "alpha-key-0123456789 "):
        assert not verify_key(bad, keys)


def test_verify_key_fails_closed_when_no_keys_are_configured():
    assert not verify_key("anything", ())
    assert not verify_key(None, ())


def test_settings_from_env():
    s = Settings.from_env({"API_KEYS": " short , ,a-long-random-key-0123", "ENABLE_DOCS": "0", "MAX_UPLOAD_MB": "5",
                           "DATABASE_URL": "postgresql+psycopg2://u:p@db/x"})
    assert s.api_keys == ("short", "a-long-random-key-0123")
    assert s.weak_keys() == ["short"] and s.enable_docs is False and s.max_upload_mb == 5
    d = Settings.from_env({})
    assert d.api_keys == () and d.max_upload_mb == 50 and d.max_rows == 500_000 and d.enable_docs is True


# ---- JSON safety -----------------------------------------------------------
def test_to_jsonable_removes_nan_numpy_and_dates():
    df = pd.DataFrame({"a": [1.0, np.nan], "d": [pd.Timestamp("2027-01-02"), pd.NaT], "n": np.array([1, 2], dtype=np.int64)})
    out = safe(to_jsonable({"table": df, "x": np.float64("inf"), "i": np.int32(3), "t": (1, 2), "none": None}))
    assert out["table"][0] == {"a": 1.0, "d": "2027-01-02T00:00:00", "n": 1}
    assert out["table"][1]["a"] is None and out["table"][1]["d"] is None
    assert out["x"] is None and out["i"] == 3 and out["t"] == [1, 2]


# ---- table mapping ---------------------------------------------------------
def test_lines_survive_the_round_trip_through_database_frames():
    lines = make_lines(40)
    back = frames.db_to_lines(frames.lines_to_db(lines, "abc123"))
    assert list(back["OrderNumber"]) == [str(v) for v in lines["OrderNumber"]]
    assert list(back["SKU"]) == [str(v) for v in lines["SKU"]]
    assert list(back["DATE"]) == list(lines["DATE"]) and np.allclose(back["PCS"], lines["PCS"])
    x0, y0 = ft.parse_coord(lines["Coord"])
    x1, y1 = ft.parse_coord(back["Coord"])
    assert np.allclose(x0, x1) and np.allclose(y0, y1)


def test_missing_optional_columns_get_safe_defaults():
    db = frames.lines_to_db(make_lines(5), "abc")
    assert (db["reference_id"] == db["sku"]).all() and (db["location"] == "").all() and db["cell"].isna().all()


def test_planner_gives_the_same_distance_before_and_after_storage():
    lines = make_lines(60)
    back = frames.db_to_lines(frames.lines_to_db(lines, "abc"))
    a = bt.compare_strategies(lines, ["fcfs"], 8, None, None, Y_LOW, Y_HIGH)["summary"]["distance_m"].iloc[0]
    b = bt.compare_strategies(back, ["fcfs"], 8, None, None, Y_LOW, Y_HIGH)["summary"]["distance_m"].iloc[0]
    assert abs(a - b) < 1e-6


def test_companion_files_round_trip_and_validate():
    lines = make_lines(30)
    master, orders = make_master(lines), make_orders(lines)
    m2 = frames.db_to_master(frames.master_to_db(master, "d"))
    o2 = frames.db_to_orders(frames.orders_to_db(orders, "d"))
    assert list(m2["Family"]) == list(master["Family"]) and list(o2["Wilaya"]) == list(orders["Wilaya"])
    assert frames.validate_companions(master, orders) == []
    assert "sku_master is missing column: Family" in frames.validate_companions(master.drop(columns=["Family"]), None)
    assert "orders is missing column: Wilaya" in frames.validate_companions(None, orders.drop(columns=["Wilaya"]))
    bad = orders.copy()
    bad.loc[0, "DATE"] = "2027-01-01"
    assert any("not dd/mm/yyyy" in e for e in frames.validate_companions(None, bad))


def test_rejected_lines_keep_reason_and_raw_row():
    d = make_lines(10)
    d.loc[0, "PCS"] = 0
    v = bt.validate_orderlines(d, Y_LOW, Y_HIGH)
    db = frames.rejected_to_db(v["rejected"], "abc")
    assert len(db) == len(v["rejected"]) and db["reason"].str.len().gt(0).all()
    assert all("SKU" in json.loads(r) for r in db["raw"])


# ---- services (what each endpoint does) --------------------------------------
@pytest.fixture(scope="module")
def stored():
    """Data as the API sees it: everything went through the database frames (text keys)."""
    lines = make_lines(80, days=6)
    master, orders = make_master(lines), make_orders(lines)
    return (frames.db_to_lines(frames.lines_to_db(lines, "d")), frames.db_to_master(frames.master_to_db(master, "d")),
            frames.db_to_orders(frames.orders_to_db(orders, "d")))


def test_kpis_payload_and_filters(stored):
    lines, master, orders = stored
    full = safe(services.kpis_payload(lines, master, orders))
    assert full["summary"]["orders"] == lines["OrderNumber"].nunique() and "wilaya" in full and "family" in full
    fam = safe(services.kpis_payload(lines, master, orders, families=["Froid"]))
    wil = safe(services.kpis_payload(lines, master, orders, wilayas=["Alger"]))
    assert 0 < fam["lines_in_scope"] < full["lines_in_scope"] and 0 < wil["lines_in_scope"] < full["lines_in_scope"]
    with pytest.raises(ValueError):
        services.kpis_payload(lines, master, orders, families=["Does not exist"])


def test_kpis_payload_works_without_companions(stored):
    out = safe(services.kpis_payload(stored[0]))
    assert "wilaya" not in out and out["summary"]["lines"] == len(stored[0])


def test_waves_payload(stored):
    out = safe(services.waves_payload(stored[0], Y_LOW, Y_HIGH, 1, 8))
    rows = out["results"]
    assert [r["wave_size"] for r in rows] == list(range(1, 9)) and rows[0]["saving_vs_first"] == 0
    assert rows[-1]["distance_m"] < rows[0]["distance_m"]
    for bad in ((5, 2), (1, 60)):
        with pytest.raises(ValueError):
            services.waves_payload(stored[0], Y_LOW, Y_HIGH, *bad)


def test_plans_payload_and_assignments_option(stored):
    params = {"strategies": ["fcfs", "cutoff_daily", "zone"], "wave_orders": 8, "max_lines": 6, "max_units": None}
    res = services.plan(stored[0], params, Y_LOW, Y_HIGH)
    small = safe(services.plans_payload(res))
    big = safe(services.plans_payload(res, include_assignments=True))
    assert len(small["summary"]) == 3 and "assignments" not in small and "assignments" in big
    assert set(small["waves"]) == set(small["unassigned"]) == {"fcfs", "cutoff_daily", "zone"}


def test_export_bytes_is_a_readable_workbook_with_run_info_first(stored):
    params = {"strategies": ["fcfs"], "wave_orders": 8, "max_lines": None, "max_units": None}
    res = services.plan(stored[0], params, Y_LOW, Y_HIGH)
    ds = {"rows_total": len(stored[0]), "rows_accepted": len(stored[0]), "rows_rejected": 0,
          "orders_total": stored[0]["OrderNumber"].nunique(), "orders_held": 0}
    data = services.export_bytes("fcfs", res, ds, pd.DataFrame(columns=["csv_line", "reason", "raw"]), {"dataset": "t"})
    assert data[:2] == b"PK"
    wb = openpyxl.load_workbook(io.BytesIO(data))
    assert wb.sheetnames[0] == "Run info" and "Strategy comparison" in wb.sheetnames


def test_slotting_and_labour_payloads_are_json_safe(stored):
    s = safe(services.slotting_payload(stored[0], 8, Y_LOW, Y_HIGH))
    assert s["abc_m"] <= s["random_m"] and len(s["moves"]) <= services.MAX_MOVES
    p = {"wave_orders": 8, "speed": 0.8, "wage": 175, "sec_per_line": 30, "sec_per_wave": 120, "shift_hours": 8,
         "utilisation": 0.75, "target_lines_per_day": 1000}
    lab = safe(services.labour_payload(stored[0], p, Y_LOW, Y_HIGH))
    assert lab["summary"]["peak_pickers"] >= lab["summary"]["avg_pickers"] > 0
    assert abs(lab["summary"]["total_cost_dzd"] - sum(d["cost_dzd"] for d in lab["days"])) < 1e-6
