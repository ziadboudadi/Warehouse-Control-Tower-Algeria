"""Tests for the routing model and helpers (run: uv run pytest)."""
import numpy as np
import pandas as pd

import features as ft


def test_nn_route_same_alley_is_a_straight_walk():
    path, length = ft.nn_route(np.array([[2.0, 30.0]]), 5.5, 105.0)
    # depot (0, 5.5) -> (2, 30): via front aisle = 2 + 24.5 ; back again
    assert abs(length - 2 * (2.0 + 24.5)) < 1e-9 and path[0] == path[-1]


def test_nn_route_with_no_points_is_zero():
    assert ft.nn_route(np.empty((0, 2)), 5.5, 105.0)[1] == 0.0


def test_expand_path_starts_and_ends_at_depot():
    path, _ = ft.nn_route(np.array([[2.0, 30.0], [9.0, 20.0]]), 5.5, 105.0)
    drawn = ft.expand_path(path, 5.5, 105.0)
    assert drawn[0] == drawn[-1] == (0.0, 5.5) and len(drawn) >= len(path)


def test_wave_ids_group_orders_in_sequence():
    df = pd.DataFrame({"DATE": ["01/01/2027"] * 6, "OrderNumber": [1, 1, 2, 3, 3, 4]})
    w = ft.wave_ids(df, 2)
    assert w.iloc[0] == w.iloc[2] and w.iloc[3] != w.iloc[0]


def test_abc_reslot_is_not_worse_than_random():
    rng = np.random.default_rng(0)
    rows = []
    for o in range(300):
        for s in rng.choice(30, size=3, replace=False, p=np.arange(30, 0, -1) / np.arange(30, 0, -1).sum()):
            rows.append({"DATE": "01/01/2027", "OrderNumber": o, "SKU": int(s),
                         "Coord": f"[{2 + 3.5 * (s % 8)}, {5.5 + 3 * s}]"})
    df = pd.DataFrame(rows)
    r = ft.slotting_study(df, 10, 5.5, 105.0)
    assert r["abc"] <= r["random"]


def test_only_single_select_queries_are_allowed():
    assert ft.is_safe_select("SELECT 1") and ft.is_safe_select("with a as (select 1) select * from a")
    for bad in ("DROP TABLE x", "select 1; select 2", "delete from t", "select 1 from t; drop table t"):
        assert not ft.is_safe_select(bad)


def test_db_frames_use_snake_case_and_numeric_coordinates():
    df = pd.DataFrame({"DATE": ["01/01/2027"], "OrderNumber": [1], "SKU": [5], "PCS": [2], "ReferenceID": [5],
                       "Location": ["A0101100"], "Alley_Number": ["A01"], "Cellule": [1], "Coord": ["[1.5, 6.0]"],
                       "AlleyCell": ["A0101"]})
    t = ft.db_frames(df, None, None)["order_lines"]
    assert {"order_date", "order_number", "coord_x", "coord_y"} <= set(t.columns) and t["coord_y"].iloc[0] == 6.0
