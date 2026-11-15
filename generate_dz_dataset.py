"""Synthetic Algerian order-lines generator for the picking-route app (two profiles).

Profiles
  food          Algerian food distribution (semoule, huile, sucre ...)            -> *_dz.csv
  brandt_setif  Brandt appliances, Setif plant (Froid, Lavage, Clim, CTV ...)    -> *_brandt_setif.csv

Each run writes three files (tag = dz or brandt_setif):
  df_lines_<tag>.csv    EXACT schema expected by the app
  sku_master_<tag>.csv  SKU -> product name, family, location
  orders_<tag>.csv      OrderNumber -> date, wilaya

Usage:
  python generate_dz_dataset.py --profile food --out-dir static/in
  python generate_dz_dataset.py --profile brandt_setif --out-dir static/in --n-lines 30000
"""
from __future__ import annotations

import argparse
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SCHEMA = ["DATE", "OrderNumber", "SKU", "PCS", "ReferenceID", "Location",
          "Alley_Number", "Cellule", "Coord", "AlleyCell"]

BASE: dict = {
    "n_lines": 20_000,
    "lines_per_order": [1, 2, 3, 4, 5, 6],
    "lines_per_order_p": [0.35, 0.25, 0.18, 0.12, 0.06, 0.04],
    "first_order_number": 1_000_001,
    "start_date": date(2027, 1, 1),
    "horizon_days": 120,
    # Python weekday(): Mon=0 ... Sun=6. Algerian weekend = Friday + Saturday; peaks Sunday + Thursday
    "weekday_weights": {0: 1.0, 1: 1.0, 2: 1.0, 3: 1.4, 4: 0.3, 5: 0.4, 6: 1.5},
    "date_format": "%d/%m/%Y",
    "ramadan_start": date(2027, 2, 8),   # approximate
    "ramadan_days": 30, "pre_ramadan_days": 21,
    "season": {"base": 1.0, "pre_peak": 1.6, "during": 1.4, "post_dip": 0.7, "post_days": 14},
    "y_low": 5.5, "pareto_alpha": 1.1, "slotting": "abc", "pcs_geometric_p": 0.45,
}

PROFILES: dict = {
    "food": {**BASE, "tag": "dz", "n_skus": 300, "y_high": 50.0, "n_alleys": 20, "n_cells": 50,
             "x_start": 1.5, "alley_spacing": 1.8, "cell_length": 0.86, "threshold": 35},
    # Setif/Brandt: 12 docks, wide forklift aisles (3-3.5 m per Lahneche 2025); zone size is an ASSUMPTION
    "brandt_setif": {**BASE, "tag": "brandt_setif", "n_skus": 240, "horizon_days": 365,
                     "lines_per_order": [1, 2, 3, 4, 5, 6, 7, 8],
                     "lines_per_order_p": [0.25, 0.22, 0.17, 0.12, 0.09, 0.07, 0.05, 0.03],
                     "pareto_alpha": 1.0, "pcs_geometric_p": 0.30,
                     "y_high": 105.0, "n_alleys": 24, "n_cells": 100,
                     "x_start": 2.0, "alley_spacing": 3.5, "cell_length": 1.0, "threshold": 60},
}

FOOD_FAMILIES = ["Semoule", "Couscous", "Huile de table", "Sucre", "Lait", "Eau minérale", "Café",
                 "Tomate en conserve", "Farine", "Pâtes", "Dattes", "Lentilles", "Pois chiches", "Riz", "Thé",
                 "Harissa", "Olives", "Sardines en conserve", "Fromage fondu", "Confiture", "Biscuits", "Jus",
                 "Levure", "Sel"]
FOOD_FORMATS = ["petit format", "format moyen", "grand format"]

# Brandt families: Froid/Lavage/Clim/CTV are named in the theses; Cuisson/Lave-vaisselle are assumptions
BRANDT_BASES = {
    "Froid": ["Réfrigérateur 2 portes", "Réfrigérateur combiné", "Congélateur coffre", "Congélateur vertical"],
    "Lavage": ["Lave-linge 6 kg", "Lave-linge 7 kg", "Lave-linge 8 kg", "Lave-linge 9 kg"],
    "Clim": ["Climatiseur 9000 BTU", "Climatiseur 12000 BTU", "Climatiseur 18000 BTU", "Climatiseur 24000 BTU"],
    "CTV": ['Téléviseur 32"', 'Téléviseur 43"', 'Téléviseur 50"', 'Téléviseur 55"'],
    "Cuisson": ["Cuisinière 4 feux", "Cuisinière 5 feux", "Plaque de cuisson"],
    "Lave-vaisselle": ["Lave-vaisselle 12 couverts", "Lave-vaisselle 14 couverts"],
}
VARIANTS = [f"{c} {s}" for c in ["Blanc", "Inox", "Gris", "Noir"] for s in ["S1", "S2", "S3"]]
# Month factors Jan..Dec (ASSUMPTION: air-conditioners peak in summer, fridges follow)
SEASON_MONTHS = {
    "Clim": [0.3, 0.3, 0.5, 0.8, 1.5, 2.5, 3.0, 2.5, 1.2, 0.6, 0.4, 0.3],
    "Froid": [0.8, 0.8, 0.9, 1.0, 1.3, 1.5, 1.5, 1.4, 1.0, 0.9, 0.8, 0.8],
}
WILAYAS = {"Alger": 12, "Oran": 7, "Constantine": 4, "Sétif": 5, "Blida": 4, "Annaba": 3,
           "Tizi Ouzou": 4, "Batna": 4, "Béjaïa": 3, "Tlemcen": 3, "Biskra": 3, "Ouargla": 2}


def day_weights(cfg: dict) -> tuple[list[date], np.ndarray]:
    """Weight per day = weekday pattern x Ramadan seasonality."""
    s, r0 = cfg["season"], cfg["ramadan_start"]
    pre = timedelta(days=cfg["pre_ramadan_days"])
    r1 = r0 + timedelta(days=cfg["ramadan_days"])
    days = [cfg["start_date"] + timedelta(days=i) for i in range(cfg["horizon_days"])]
    w = []
    for d in days:
        if r0 - pre <= d < r0:
            season = s["base"] + (s["pre_peak"] - s["base"]) * (d - (r0 - pre)).days / cfg["pre_ramadan_days"]
        elif r0 <= d < r1:
            season = s["during"]
        elif r1 <= d < r1 + timedelta(days=s["post_days"]):
            season = s["post_dip"]
        else:
            season = s["base"]
        w.append(cfg["weekday_weights"][d.weekday()] * season)
    return days, np.array(w) / sum(w)


def product_names(profile: str, n: int, rng: np.random.Generator) -> list[tuple[str, str]]:
    """(family, product name) list, shuffled and cut to n."""
    if profile == "food":
        names = [(f, f"{f} {fmt} - Marque {b}") for f in FOOD_FAMILIES for fmt in FOOD_FORMATS for b in "ABCDE"]
    else:
        names = [(fam, f"{base} - {v}") for fam, bases in BRANDT_BASES.items() for base in bases for v in VARIANTS]
    return [names[i] for i in rng.permutation(len(names))[:n]]


def build_catalogue(cfg: dict, profile: str, rng: np.random.Generator) -> pd.DataFrame:
    """One row per SKU: name, popularity, fixed storage cell and coordinates."""
    names = product_names(profile, cfg["n_skus"], rng)
    n = len(names)
    pop = 1.0 / np.arange(1, n + 1) ** cfg["pareto_alpha"]
    pop /= pop.sum()
    grid = [(a, c) for a in range(1, cfg["n_alleys"] + 1) for c in range(1, cfg["n_cells"] + 1)]
    cells = [grid[i] for i in rng.permutation(len(grid))[:n]]
    if cfg["slotting"] == "abc":                     # nearest to the depot first -> best sellers
        cells.sort(key=lambda ac: (ac[0] - 1) / cfg["n_alleys"] + (ac[1] - 1) / cfg["n_cells"])
    rows = []
    for rank, ((family, name), (a, c)) in enumerate(zip(names, cells)):
        x = round(cfg["x_start"] + (a - 1) * cfg["alley_spacing"], 1)
        y = round(cfg["y_low"] + (c - 1) * cfg["cell_length"], 1)
        assert cfg["y_low"] <= y <= cfg["y_high"], "cell outside warehouse bounds"
        alley, alley_cell = f"A{a:02d}", f"A{a:02d}{c:02d}"
        rows.append({"SKU": 100_000 + rank * 7 + 1, "ProductName": name, "Family": family, "popularity": pop[rank],
                     "Alley_Number": alley, "Cellule": c, "AlleyCell": alley_cell,
                     "Location": f"{alley_cell}{int(rng.integers(100, 600))}", "Coord": f"[{x}, {y}]"})
    return pd.DataFrame(rows)


def month_probabilities(cat: pd.DataFrame, profile: str) -> dict[int, np.ndarray]:
    """SKU probability vector per calendar month (family seasonality x popularity)."""
    out = {}
    for m in range(1, 13):
        f = cat["Family"].map(lambda fam: SEASON_MONTHS.get(fam, [1.0] * 12)[m - 1] if profile != "food" else 1.0)
        p = cat["popularity"].to_numpy() * f.to_numpy()
        out[m] = p / p.sum()
    return out


def generate(cfg: dict, profile: str, seed: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    days, w = day_weights(cfg)
    cat = build_catalogue(cfg, profile, rng)
    p_month = month_probabilities(cat, profile)
    mean_lines = float(np.dot(cfg["lines_per_order"], cfg["lines_per_order_p"]))
    n_orders = math.ceil(cfg["n_lines"] / mean_lines * 1.15)
    order_days = np.sort(rng.choice(len(days), size=n_orders, p=w))      # chronological order
    wil_names = list(WILAYAS)
    wil_p = np.array(list(WILAYAS.values()), dtype=float)
    wil_p /= wil_p.sum()
    lines, orders, total = [], [], 0
    for i, di in enumerate(order_days):
        onum = cfg["first_order_number"] + i
        k = int(rng.choice(cfg["lines_per_order"], p=cfg["lines_per_order_p"]))
        day = days[di].strftime(cfg["date_format"])
        orders.append({"OrderNumber": onum, "DATE": day, "Wilaya": str(rng.choice(wil_names, p=wil_p))})
        for idx in rng.choice(len(cat), size=k, replace=False, p=p_month[days[di].month]):
            r = cat.iloc[idx]
            lines.append({"DATE": day, "OrderNumber": onum, "SKU": r["SKU"],
                          "PCS": int(rng.geometric(cfg["pcs_geometric_p"])), "ReferenceID": r["SKU"],
                          "Location": r["Location"], "Alley_Number": r["Alley_Number"], "Cellule": r["Cellule"],
                          "Coord": r["Coord"], "AlleyCell": r["AlleyCell"]})
        total += k
        if total >= cfg["n_lines"]:
            break
    df = pd.DataFrame(lines)[SCHEMA]
    return df, cat[["SKU", "ProductName", "Family", "Location", "Coord"]], pd.DataFrame(orders)


def validate(df: pd.DataFrame, cfg: dict, template: Path | None) -> None:
    assert list(df.columns) == SCHEMA, "column names/order differ from the README schema"
    ys = df["Coord"].map(lambda s: float(s.strip("[]").split(",")[1]))
    assert ys.between(cfg["y_low"], cfg["y_high"]).all(), "y outside layout bounds"
    assert df["PCS"].ge(1).all() and df["OrderNumber"].is_monotonic_increasing
    if template and template.exists():
        t = pd.read_csv(template, nrows=200)
        assert list(t.columns) == SCHEMA, f"template columns differ: {list(t.columns)}"
        print("Template check vs original CSV: OK")


def report(df: pd.DataFrame, sku_master: pd.DataFrame, orders: pd.DataFrame, cfg: dict) -> None:
    print(f"Rows: {len(df):,} | Orders: {df['OrderNumber'].nunique():,} | "
          f"Avg lines/order: {len(df) / df['OrderNumber'].nunique():.2f} | Distinct locations: {df['Location'].nunique()}")
    top = df["SKU"].value_counts().head(5).rename("lines").to_frame().join(sku_master.set_index("SKU")["ProductName"])
    print("Top 5 SKUs:\n", top.to_string())
    print("Top wilayas:\n", orders["Wilaya"].value_counts().head(4).to_string())
    print(f"APP LAYOUT -> set Y_LOW={cfg['y_low']}, Y_HIGH={cfg['y_high']}, threshold={cfg['threshold']}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--profile", choices=list(PROFILES), default="food")
    p.add_argument("--out-dir", default="static/in")
    p.add_argument("--template", default=None, help="original df_lines.csv to validate against")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--n-lines", type=int, default=None)
    a = p.parse_args()
    cfg = dict(PROFILES[a.profile])
    if a.n_lines:
        cfg["n_lines"] = a.n_lines
    df, sku_master, orders = generate(cfg, a.profile, a.seed)
    validate(df, cfg, Path(a.template) if a.template else None)
    out, tag = Path(a.out_dir), cfg["tag"]
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / f"df_lines_{tag}.csv", index=False)
    sku_master.to_csv(out / f"sku_master_{tag}.csv", index=False)
    orders.to_csv(out / f"orders_{tag}.csv", index=False)
    report(df, sku_master, orders, cfg)
    print(f"Saved df_lines_{tag}.csv, sku_master_{tag}.csv, orders_{tag}.csv in {out}/")


if __name__ == "__main__":
    main()
