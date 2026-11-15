"""HTTP tests for the API (need fastapi, sqlalchemy and httpx; skipped when they are missing).

Run with: uv run pytest tests/test_api_endpoints.py
Uses a temporary SQLite file; the same SQLAlchemy code runs on PostgreSQL in production."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from api.main import create_app  # noqa: E402
from api.settings import Settings  # noqa: E402
from api_helpers import make_lines, make_master, make_orders  # noqa: E402

KEY = "test-key-0123456789abcdef"
H = {"X-API-Key": KEY}


def csv(df):
    return df.to_csv(index=False).encode()


@pytest.fixture
def client(tmp_path):
    s = Settings(database_url=f"sqlite:///{tmp_path}/t.db", api_keys=(KEY,), max_upload_mb=1, max_rows=5000, enable_docs=False)
    return TestClient(create_app(s))


def upload(client, lines=None, orders=None, master=None, **form):
    lines = make_lines(60, days=5) if lines is None else lines
    files = {"lines": ("lines.csv", csv(lines), "text/csv")}
    if orders is not None:
        files["orders"] = ("orders.csv", csv(orders), "text/csv")
    if master is not None:
        files["sku_master"] = ("sku_master.csv", csv(master), "text/csv")
    return client.post("/v1/datasets", headers=H, data={"name": "test", "y_low": "5.5", "y_high": "105", **form}, files=files)


def dataset_id(client, **kw):
    r = upload(client, **kw)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_health_is_public_and_reports_the_database(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": "ok"}


def test_v1_needs_a_valid_api_key(client):
    assert client.get("/v1/datasets").status_code == 401
    assert client.get("/v1/datasets", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/v1/datasets", headers=H).status_code == 200


def test_server_without_keys_fails_closed(tmp_path):
    c = TestClient(create_app(Settings(database_url=f"sqlite:///{tmp_path}/n.db", api_keys=())))
    assert c.get("/v1/datasets", headers=H).status_code == 503


def test_docs_are_hidden_when_disabled(client):
    assert client.get("/docs").status_code == 404 and client.get("/openapi.json").status_code == 404


def test_upload_valid_dataset(client):
    lines = make_lines(60, days=5)
    r = upload(client, lines=lines)
    body = r.json()
    assert r.status_code == 201 and len(body["id"]) == 32
    assert body["validation"]["accepted"] == len(lines) and body["validation"]["rejected"] == 0


def test_upload_rejects_a_file_with_a_missing_column(client):
    r = upload(client, lines=make_lines(10).drop(columns=["PCS"]))
    assert r.status_code == 400 and "Missing column: PCS" in r.json()["detail"]["errors"]


def test_upload_keeps_rejected_lines_with_reasons(client):
    d = make_lines(30)
    d.loc[0, "PCS"] = 0
    r = upload(client, lines=d)
    assert r.status_code == 201 and r.json()["validation"]["rejected"] > 0
    rej = client.get(f"/v1/datasets/{r.json()['id']}/rejected", headers=H).json()
    assert rej and all(row["reason"] for row in rej)


def test_upload_limits_and_bad_input(client):
    assert client.post("/v1/datasets", headers=H, data={"name": "x"}, files={"lines": ("a.csv", b"\x00\x01\x02", "text/csv")}).status_code == 400
    assert client.post("/v1/datasets", headers=H, data={"name": "x"}, files={"lines": ("a.csv", b"x" * (1024 * 1024 + 10), "text/csv")}).status_code == 413
    assert upload(client, lines=make_lines(3000, days=20)).status_code == 413          # more than max_rows lines
    assert upload(client, y_low="50", y_high="10").status_code == 422


def test_dataset_lifecycle_and_unknown_ids(client):
    ds = dataset_id(client)
    assert any(d["id"] == ds for d in client.get("/v1/datasets", headers=H).json())
    assert client.get(f"/v1/datasets/{ds}", headers=H).json()["name"] == "test"
    assert client.delete(f"/v1/datasets/{ds}", headers=H).status_code == 204
    assert client.get(f"/v1/datasets/{ds}", headers=H).status_code == 404
    assert client.delete(f"/v1/datasets/{ds}", headers=H).status_code == 404
    assert client.get("/v1/datasets/does-not-exist/kpis", headers=H).status_code == 404


def test_kpis_with_companions_and_filters(client):
    lines = make_lines(60, days=5)
    ds = dataset_id(client, lines=lines, orders=make_orders(lines), master=make_master(lines))
    full = client.get(f"/v1/datasets/{ds}/kpis", headers=H).json()
    assert "wilaya" in full and "family" in full
    part = client.get(f"/v1/datasets/{ds}/kpis", headers=H, params={"wilayas": ["Alger"]}).json()
    assert 0 < part["lines_in_scope"] < full["lines_in_scope"]
    assert client.get(f"/v1/datasets/{ds}/kpis", headers=H, params={"families": ["Nope"]}).status_code == 422


def test_wave_simulation_plans_export_slotting_labour(client):
    ds = dataset_id(client)
    w = client.post(f"/v1/datasets/{ds}/simulations/waves", headers=H, json={"n_min": 1, "n_max": 6}).json()
    assert [r["wave_size"] for r in w["results"]] == [1, 2, 3, 4, 5, 6]
    p = client.post(f"/v1/datasets/{ds}/plans", headers=H, json={"wave_orders": 8, "max_lines": 6})
    assert p.status_code == 200 and len(p.json()["summary"]) == 3
    x = client.post(f"/v1/datasets/{ds}/plans/export", headers=H, json={"wave_orders": 8, "strategy": "zone"})
    assert x.status_code == 200 and x.content[:2] == b"PK" and "spreadsheetml" in x.headers["content-type"]
    s = client.post(f"/v1/datasets/{ds}/slotting", headers=H, json={"wave_orders": 8}).json()
    assert s["abc_m"] <= s["random_m"]
    lab = client.post(f"/v1/datasets/{ds}/labour", headers=H, json={"wave_orders": 8, "target_lines_per_day": 800}).json()
    assert lab["summary"]["peak_pickers"] >= 1 and lab["days"]


def test_bad_parameters_are_rejected_with_422(client):
    ds = dataset_id(client)
    assert client.post(f"/v1/datasets/{ds}/plans", headers=H, json={"wave_orders": 0}).status_code == 422
    assert client.post(f"/v1/datasets/{ds}/plans", headers=H, json={"strategies": ["magic"]}).status_code == 422
    assert client.post(f"/v1/datasets/{ds}/simulations/waves", headers=H, json={"n_min": 9, "n_max": 3}).status_code == 422
    assert client.post(f"/v1/datasets/{ds}/labour", headers=H, json={"speed": 0}).status_code == 422
    assert client.post(f"/v1/datasets/{ds}/plans/export", headers=H, json={"strategies": ["fcfs"], "strategy": "zone"}).status_code == 422
