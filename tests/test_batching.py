"""Tests for validation, wave planning and strategy comparison (run: uv run pytest)."""
import numpy as np
import pandas as pd

import batching as bt

Y_LOW, Y_HIGH = 5.5, 105.0


def make_lines(n_orders=60, seed=1, days=3):
    """Small valid dataset: orders of 1-4 lines over a few days, 12 SKUs with fixed locations."""
    rng = np.random.default_rng(seed)
    locs = {100 + i: f"[{2 + 3.5 * (i % 6)}, {5.5 + 4 * i}]" for i in range(12)}
    rows = []
    for o in range(1, n_orders + 1):
        day = f"{1 + (o - 1) * days // n_orders:02d}/01/2027"
        for sku in rng.choice(list(locs), size=int(rng.integers(1, 5)), replace=False):
            rows.append({"DATE": day, "OrderNumber": o, "SKU": int(sku), "PCS": int(rng.integers(1, 6)),
                         "Coord": locs[int(sku)]})
    return pd.DataFrame(rows)


def test_valid_data_is_fully_accepted():
    v = bt.validate_orderlines(make_lines(), Y_LOW, Y_HIGH)
    assert v["errors"] == [] and v["summary"]["rejected"] == 0
    assert v["summary"]["accepted"] == v["summary"]["rows"]


def test_missing_column_is_an_error_not_a_crash():
    v = bt.validate_orderlines(make_lines().drop(columns=["PCS"]), Y_LOW, Y_HIGH)
    assert "Missing column: PCS" in v["errors"] and v["clean"].empty


def test_empty_file():
    v = bt.validate_orderlines(make_lines().iloc[0:0], Y_LOW, Y_HIGH)
    assert v["errors"] == ["The dataset has no rows."]


def test_bad_values_are_rejected_with_reason_and_order_is_held():
    d = make_lines(10).reset_index(drop=True)
    first_order = d["OrderNumber"].iloc[0]
    d.loc[0, "PCS"] = 0                       # invalid quantity
    d.loc[d.index[-1], "Coord"] = "[3, 999]"  # y out of bounds
    d.loc[d.index[-2], "DATE"] = "2027-01-01"  # wrong date format
    d.loc[d.index[-3], "SKU"] = None
    v = bt.validate_orderlines(d, Y_LOW, Y_HIGH)
    reasons = " | ".join(v["rejected"]["reason"])
    for text in ("PCS must be greater than 0", "outside", "DATE is not", "Empty value in SKU"):
        assert text in reasons
    assert first_order not in set(v["clean"]["OrderNumber"])          # whole order held back
    assert v["summary"]["rejected"] + v["summary"]["accepted"] == v["summary"]["rows"]   # nothing lost silently
    assert (v["rejected"]["csv_line"] >= 2).all()


def test_every_order_assigned_exactly_once():
    clean = bt.validate_orderlines(make_lines(), Y_LOW, Y_HIGH)["clean"]
    for s in bt.STRATEGIES:
        a = bt.plan_waves(clean, s, wave_orders=7)
        assert a["OrderNumber"].is_unique
        assert set(a["OrderNumber"]) == set(clean["OrderNumber"])
        assert (a["status"] == "assigned").all()


def test_wave_size_in_orders_is_respected():
    clean = make_lines(50)
    a = bt.plan_waves(clean, "fcfs", wave_orders=6)
    assert a.groupby("wave_id").size().max() <= 6


def test_capacity_in_lines_is_respected_and_oversize_order_is_unassigned_with_reason():
    clean = make_lines(60)
    a = bt.plan_waves(clean, "fcfs", wave_orders=50, max_lines=5)
    w = bt.evaluate_waves(clean, a, Y_LOW, Y_HIGH)
    assert w["lines"].max() <= 5
    big = clean.groupby("OrderNumber").size()
    too_big = set(big[big > 5].index)
    un = a[a["status"] == "unassigned"]
    assert set(un["OrderNumber"]) == too_big
    assert un["reason"].str.contains("above the wave capacity").all()


def test_units_capacity_is_respected():
    clean = make_lines(40)
    a = bt.plan_waves(clean, "fcfs", wave_orders=50, max_units=12)
    w = bt.evaluate_waves(clean, a, Y_LOW, Y_HIGH)
    assert (w["units"] <= 12).all()


def test_daily_cutoff_never_mixes_days():
    clean = make_lines(60, days=3)
    for s in ("cutoff_daily", "zone"):
        a = bt.plan_waves(clean, s, wave_orders=8)
        assert (a.groupby("wave_id")["DATE"].nunique() == 1).all()


def test_all_strategies_return_the_same_schema():
    clean = make_lines()
    res = bt.compare_strategies(clean, list(bt.STRATEGIES), 8, None, None, Y_LOW, Y_HIGH)
    for s in bt.STRATEGIES:
        assert list(res["assignments"][s].columns) == bt.ASSIGN_COLUMNS
        assert list(res["waves"][s].columns) == bt.WAVE_COLUMNS
    assert len(res["summary"]) == 3 and "saving_vs_baseline" in res["summary"].columns


def test_results_are_reproducible():
    clean = make_lines()
    a = bt.compare_strategies(clean, ["fcfs", "zone"], 8, None, None, Y_LOW, Y_HIGH)["summary"].drop(columns="runtime_s")
    b = bt.compare_strategies(clean, ["fcfs", "zone"], 8, None, None, Y_LOW, Y_HIGH)["summary"].drop(columns="runtime_s")
    pd.testing.assert_frame_equal(a, b)


def test_single_wave_when_wave_size_is_large():
    clean = make_lines(20, days=1)
    a = bt.plan_waves(clean, "fcfs", wave_orders=1000)
    assert a["wave_id"].nunique() == 1


def test_no_results_when_everything_is_invalid():
    d = make_lines(5)
    d["PCS"] = 0
    v = bt.validate_orderlines(d, Y_LOW, Y_HIGH)
    assert v["clean"].empty
    res = bt.compare_strategies(v["clean"], list(bt.STRATEGIES), 5, None, None, Y_LOW, Y_HIGH)
    assert (res["summary"]["waves"] == 0).all() and (res["summary"]["distance_m"] == 0).all()


def test_large_input_runs():
    clean = make_lines(1500, days=10)
    res = bt.compare_strategies(clean, ["fcfs"], 10, None, None, Y_LOW, Y_HIGH)
    assert res["summary"]["orders_assigned"].iloc[0] == 1500


def test_summary_and_waves_use_the_same_numbers():
    clean = make_lines()
    res = bt.compare_strategies(clean, ["fcfs"], 8, None, None, Y_LOW, Y_HIGH)
    assert abs(res["summary"]["distance_m"].iloc[0] - res["waves"]["fcfs"]["distance_m"].sum()) < 1e-6


def test_report_has_run_info_and_unassigned_sheet():
    clean = make_lines()
    v = bt.validate_orderlines(clean, Y_LOW, Y_HIGH)
    res = bt.compare_strategies(v["clean"], ["fcfs"], 8, 4, None, Y_LOW, Y_HIGH)
    sheets = bt.report_sheets("fcfs", res, v, {"wave_orders": 8, "max_lines": 4})
    assert list(sheets)[0] == "Run info" and "Unassigned orders" in sheets
    assert "wave_orders" in set(sheets["Run info"]["Item"])
