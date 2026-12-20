"""What each endpoint does, as pure functions on DataFrames (no FastAPI, no database)."""
from algorithms import batching as bt
from algorithms import routing as ft
from .kpis import compute_kpis
from ..utils.serialize import to_jsonable

MAX_SIM_SPAN = 49          # wave sizes simulated in one request: n_max - n_min <= 49
MAX_MOVES = 100
MAX_ASSIGNMENTS = 5000


def kpis_payload(df, master=None, orders=None, families=None, wilayas=None) -> dict:
    d = df
    if families and master is not None:
        d = d[d["SKU"].isin(master.loc[master["Family"].isin(families), "SKU"])]
    if wilayas and orders is not None:
        d = d[d["OrderNumber"].isin(orders.loc[orders["Wilaya"].isin(wilayas), "OrderNumber"])]
    if d.empty:
        raise ValueError("No order lines match the filters")
    k = compute_kpis(d, master, orders)
    return to_jsonable({**k, "lines_in_scope": len(d)})


def waves_payload(df, y_low, y_high, n_min, n_max) -> dict:
    if n_max < n_min or n_max - n_min > MAX_SIM_SPAN:
        raise ValueError(f"n_max must be >= n_min and at most {MAX_SIM_SPAN} above it")
    pos = ft.sku_positions(df)
    rows = []
    for n in range(n_min, n_max + 1):
        w = ft.simulate(df, pos, n, y_low, y_high)
        rows.append({"wave_size": n, "waves": len(w), "distance_m": float(w["distance_m"].sum())})
    base = rows[0]["distance_m"]
    for r in rows:
        r["saving_vs_first"] = 1 - r["distance_m"] / base if base else 0.0
    return to_jsonable({"model": "nearest-neighbour heuristic, alleys + front/back cross-aisles", "results": rows})


def plan(df, p: dict, y_low, y_high) -> dict:
    """Run the wave planner; returns the raw result of batching.compare_strategies."""
    return bt.compare_strategies(df, list(p["strategies"]), p["wave_orders"], p.get("max_lines"), p.get("max_units"),
                                 y_low, y_high)


def plans_payload(res: dict, include_assignments=False) -> dict:
    out = {"summary": res["summary"], "waves": res["waves"],
           "unassigned": {s: a[a["status"] == "unassigned"] for s, a in res["assignments"].items()}}
    if include_assignments:
        out["assignments"] = {s: a.head(MAX_ASSIGNMENTS) for s, a in res["assignments"].items()}
    return to_jsonable(out)


def export_bytes(strategy, res, dataset: dict, rejected_df, params: dict) -> bytes:
    validation = {"summary": {"rows": dataset["rows_total"], "accepted": dataset["rows_accepted"],
                              "rejected": dataset["rows_rejected"], "orders_total": dataset["orders_total"],
                              "orders_held": dataset["orders_held"]}, "rejected": rejected_df}
    return ft.build_excel(bt.report_sheets(strategy, res, validation, params))


def slotting_payload(df, wave_orders, y_low, y_high) -> dict:
    r = ft.slotting_study(df, wave_orders, y_low, y_high)
    return to_jsonable({"current_m": r["current"], "abc_m": r["abc"], "random_m": r["random"],
                        "saving_abc_vs_current": 1 - r["abc"] / r["current"] if r["current"] else 0.0,
                        "moves": r["moves"].head(MAX_MOVES)})


def labour_payload(df, p: dict, y_low, y_high) -> dict:
    d = ft.labour_plan(df, p["wave_orders"], y_low, y_high, p["speed"], p["wage"], p["sec_per_line"],
                       p["sec_per_wave"], p["shift_hours"], p["utilisation"], p.get("target_lines_per_day"))
    peak = d.loc[d["pickers"].idxmax()]
    return to_jsonable({"summary": {"avg_pickers": float(d["pickers"].mean()), "peak_pickers": int(peak["pickers"]),
                                    "peak_date": peak["DATE"], "total_cost_dzd": float(d["cost_dzd"].sum())},
                        "days": d})
