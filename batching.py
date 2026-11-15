"""Wave planning: data validation, wave construction and strategy comparison (no Streamlit).

Wave size is defined in ORDERS (optionally capped by lines and units per wave).
Distances come from features.nn_route: a nearest-neighbour HEURISTIC over alleys and the
front/back cross-aisles. It is not an exact optimum and not the original simulate_batch algorithm.
The data has a DATE (no time of day), so the "cut-off" is the calendar day.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

import features as ft

REQUIRED = ["DATE", "OrderNumber", "SKU", "PCS", "Coord"]
DATE_FORMAT = "%d/%m/%Y"
STRATEGIES = {
    "fcfs": "FCFS baseline: orders in arrival order, waves filled one after the other",
    "cutoff_daily": "Daily cut-off: a wave never mixes order days (FCFS inside each day)",
    "zone": "Zone sort: inside each day, orders sorted by their left-most alley, then filled",
}
HELD = "Order held: another line of this order is invalid"
ASSIGN_COLUMNS = ["OrderNumber", "DATE", "lines", "units", "wave_id", "status", "reason"]
WAVE_COLUMNS = ["wave_id", "orders", "lines", "units", "stops", "distance_m"]


# --------------------------------------------------------------------------- validation
def _empty_result(columns, errors):
    base = pd.DataFrame(columns=list(columns))
    return {"clean": base, "rejected": base.assign(csv_line=[], reason=[]), "errors": errors, "warnings": [],
            "summary": {"rows": 0, "accepted": 0, "rejected": 0, "orders_total": 0, "orders_held": 0, "reasons": {}}}


def validate_orderlines(df: pd.DataFrame, y_low: float, y_high: float) -> dict:
    """Check the order lines. Returns clean lines, rejected lines WITH a reason, errors, warnings, summary.

    A line is rejected for its own problem; the other lines of the same order are then held back too,
    because picking half an order is wrong. Nothing is dropped silently."""
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return _empty_result(df.columns, [f"Missing column: {c}" for c in missing])
    if df.empty:
        return _empty_result(df.columns, ["The dataset has no rows."])

    d = df.reset_index(drop=True).copy()
    reason = pd.Series("", index=d.index, dtype=object)

    def flag(mask, text):
        m = mask.fillna(False) & (reason == "")
        reason.loc[m] = text

    for c in REQUIRED:
        flag(d[c].isna(), f"Empty value in {c}")
    pcs = pd.to_numeric(d["PCS"], errors="coerce")
    flag(pcs.isna(), "PCS is not a number")
    flag(pcs <= 0, "PCS must be greater than 0")
    flag(pd.to_datetime(d["DATE"], format=DATE_FORMAT, errors="coerce").isna(), "DATE is not dd/mm/yyyy")
    parts = d["Coord"].astype(str).str.strip("[]() ").str.split(",", expand=True)
    x = pd.to_numeric(parts[0], errors="coerce")
    y = pd.to_numeric(parts[1], errors="coerce") if parts.shape[1] > 1 else pd.Series(np.nan, index=d.index)
    flag(x.isna() | y.isna(), 'Coord is not "[x, y]"')
    flag(x < 0, "Coord x is negative")
    flag((y < y_low) | (y > y_high), f"Coord y is outside [{y_low}, {y_high}] m")

    bad_orders = d.loc[reason != "", "OrderNumber"].dropna().unique()
    reason.loc[(reason == "") & d["OrderNumber"].isin(bad_orders)] = HELD

    clean = d.loc[reason == ""].copy()
    clean["PCS"] = pcs.loc[clean.index]
    rejected = d.loc[reason != ""].copy()
    rejected["csv_line"] = rejected.index + 2          # line 1 of the CSV is the header
    rejected["reason"] = reason.loc[rejected.index]
    warnings = []
    repeated = int(clean.duplicated(["OrderNumber", "SKU", "Coord"]).sum())
    if repeated:
        warnings.append(f"{repeated} lines repeat the same order, SKU and location; they were kept as separate lines.")
    summary = {"rows": len(d), "accepted": len(clean), "rejected": len(rejected),
               "orders_total": int(d["OrderNumber"].nunique()), "orders_held": int(len(bad_orders)),
               "reasons": rejected["reason"].value_counts().to_dict()}
    return {"clean": clean, "rejected": rejected, "errors": [], "warnings": warnings, "summary": summary}


# --------------------------------------------------------------------------- wave construction
def plan_waves(clean: pd.DataFrame, strategy: str, wave_orders: int = 10, max_lines: int | None = None,
               max_units: int | None = None) -> pd.DataFrame:
    """Give every order exactly one wave, or mark it unassigned with a reason. Deterministic (no randomness)."""
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown strategy: {strategy}")
    if wave_orders < 1:
        raise ValueError("wave_orders must be at least 1")
    if clean.empty:
        return pd.DataFrame(columns=ASSIGN_COLUMNS)
    xs, _ = ft.parse_coord(clean["Coord"])
    c = clean.assign(x_pos=xs, day_key=pd.to_datetime(clean["DATE"], format=DATE_FORMAT), seq_key=np.arange(len(clean)))
    o = (c.groupby("OrderNumber", sort=False)
          .agg(DATE=("DATE", "first"), day_key=("day_key", "first"), seq_key=("seq_key", "min"), lines=("SKU", "size"),
               units=("PCS", "sum"), min_x=("x_pos", "min")).reset_index())
    keys = ["day_key", "min_x", "seq_key"] if strategy == "zone" else ["day_key", "seq_key"]
    o = o.sort_values(keys, kind="stable").reset_index(drop=True)
    reset_by_day = strategy in ("cutoff_daily", "zone")

    wave, n_o, n_l, n_u, day = 1, 0, 0, 0, None
    wave_ids, status, why = [], [], []
    for r in o.itertuples(index=False):
        if max_lines and r.lines > max_lines:
            wave_ids.append(None); status.append("unassigned")
            why.append(f"Order has {r.lines} lines, above the wave capacity of {max_lines} lines")
            continue
        if max_units and r.units > max_units:
            wave_ids.append(None); status.append("unassigned")
            why.append(f"Order has {r.units:g} units, above the wave capacity of {max_units} units")
            continue
        new_day = reset_by_day and day is not None and r.day_key != day
        full = (n_o >= wave_orders or (max_lines and n_l + r.lines > max_lines)
                or (max_units and n_u + r.units > max_units))
        if n_o > 0 and (new_day or full):
            wave, n_o, n_l, n_u = wave + 1, 0, 0, 0
        n_o, n_l, n_u, day = n_o + 1, n_l + r.lines, n_u + r.units, r.day_key
        wave_ids.append(f"W{wave:04d}"); status.append("assigned"); why.append("")
    out = o[["OrderNumber", "DATE", "lines", "units"]].copy()
    out["wave_id"], out["status"], out["reason"] = wave_ids, status, why
    return out[ASSIGN_COLUMNS]


def evaluate_waves(clean: pd.DataFrame, assign: pd.DataFrame, y_low: float, y_high: float) -> pd.DataFrame:
    """One row per wave: orders, lines, units, stops (distinct locations) and walking distance in metres."""
    done = assign.loc[assign["status"] == "assigned", ["OrderNumber", "wave_id"]]
    if done.empty:
        return pd.DataFrame(columns=WAVE_COLUMNS)
    pos = ft.sku_positions(clean)
    m = clean[["OrderNumber", "SKU", "PCS"]].merge(done, on="OrderNumber")
    rows = []
    for w, g in m.groupby("wave_id", sort=True):
        pts = np.unique(pos.loc[g["SKU"].unique()][["x", "y"]].to_numpy(), axis=0)
        _, dist = ft.nn_route(pts, y_low, y_high)
        rows.append((w, g["OrderNumber"].nunique(), len(g), float(g["PCS"].sum()), len(pts), dist))
    return pd.DataFrame(rows, columns=WAVE_COLUMNS)


def compare_strategies(clean: pd.DataFrame, strategies: list[str], wave_orders: int, max_lines: int | None,
                       max_units: int | None, y_low: float, y_high: float) -> dict:
    """Run every strategy on the SAME lines, limits and distance model. Returns summary + per-strategy tables."""
    rows, assignments, waves = [], {}, {}
    for s in strategies:
        t0 = time.perf_counter()
        a = plan_waves(clean, s, wave_orders, max_lines, max_units)
        w = evaluate_waves(clean, a, y_low, y_high)
        elapsed = time.perf_counter() - t0
        n_assigned = int((a["status"] == "assigned").sum()) if len(a) else 0
        total_lines = int(w["lines"].sum()) if len(w) else 0
        dist = float(w["distance_m"].sum()) if len(w) else 0.0
        rows.append({"strategy": s, "waves": len(w), "orders_assigned": n_assigned,
                     "orders_unassigned": len(a) - n_assigned,
                     "assignment_rate": n_assigned / len(a) if len(a) else 0.0,
                     "avg_orders_per_wave": n_assigned / len(w) if len(w) else 0.0,
                     "avg_lines_per_wave": total_lines / len(w) if len(w) else 0.0,
                     "max_lines_per_wave": int(w["lines"].max()) if len(w) else 0,
                     "distance_m": dist, "distance_per_line_m": dist / total_lines if total_lines else 0.0,
                     "runtime_s": elapsed})
        assignments[s], waves[s] = a, w
    summary = pd.DataFrame(rows)
    if len(summary):
        base = summary.loc[summary["strategy"] == "fcfs", "distance_per_line_m"]
        ref = float(base.iloc[0]) if len(base) else float(summary["distance_per_line_m"].iloc[0])
        summary["saving_vs_baseline"] = 1 - summary["distance_per_line_m"] / ref if ref else 0.0
    return {"summary": summary, "assignments": assignments, "waves": waves}


def report_sheets(strategy: str, result: dict, validation: dict, params: dict) -> dict[str, pd.DataFrame]:
    """Sheets for the Excel report: run info first, so every export says how it was produced."""
    info = pd.DataFrame({"Item": list(params.keys()) + ["distance model", "selected strategy"],
                         "Value": [str(v) for v in params.values()] +
                                  ["Nearest-neighbour heuristic, alleys + front/back cross-aisles (metres)", strategy]})
    v = validation["summary"]
    vs = pd.DataFrame({"Item": ["rows read", "accepted", "rejected", "orders", "orders held"],
                       "Value": [v["rows"], v["accepted"], v["rejected"], v["orders_total"], v["orders_held"]]})
    a = result["assignments"][strategy]
    return {"Run info": info, "Validation": vs, "Rejected lines": validation["rejected"].head(50_000),
            "Strategy comparison": result["summary"], "Assignments": a, "Waves": result["waves"][strategy],
            "Unassigned orders": a[a["status"] == "unassigned"]}
