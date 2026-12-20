"""Warehouse analytics for the picking-route app (pure numpy/pandas, no Streamlit).

Routing model used here (illustrative, NOT the original simulate_batch algorithm):
  * pickers walk inside alleys (same x) or cross at the front (y_low) or back (y_high) cross-aisle
  * a wave route = nearest-neighbour tour from the depot [0, y_low] through every distinct location and back
"""
from __future__ import annotations

import io
import re

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- geometry
def parse_coord(series: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """'[x, y]' strings -> x and y float arrays."""
    xy = series.astype(str).str.strip("[]() ").str.split(",", expand=True).astype(float)
    return xy[0].to_numpy(), xy[1].to_numpy()


def sku_positions(df: pd.DataFrame) -> pd.DataFrame:
    """SKU -> (x, y). If a SKU appears at several coordinates, keep the most frequent one."""
    x, y = parse_coord(df["Coord"])
    t = pd.DataFrame({"SKU": df["SKU"].to_numpy(), "x": x, "y": y})
    t = (t.groupby(["SKU", "x", "y"]).size().reset_index(name="n")
          .sort_values("n", ascending=False).drop_duplicates("SKU"))
    return t.set_index("SKU")[["x", "y"]]


def _dist_to(cur: tuple[float, float], pts: np.ndarray, y_low: float, y_high: float) -> np.ndarray:
    """Walking distance from cur to every row of pts (alley walk or via a cross-aisle)."""
    px, py = cur
    qx, qy = pts[:, 0], pts[:, 1]
    via_low = np.abs(py - y_low) + np.abs(px - qx) + np.abs(qy - y_low)
    via_high = np.abs(y_high - py) + np.abs(px - qx) + np.abs(y_high - qy)
    return np.where(qx == px, np.abs(py - qy), np.minimum(via_low, via_high))


def depot_distances(pos: pd.DataFrame, y_low: float, y_high: float) -> pd.Series:
    """Walking distance from the depot to every SKU location."""
    d = _dist_to((0.0, float(y_low)), pos[["x", "y"]].to_numpy(), y_low, y_high)
    return pd.Series(d, index=pos.index, name="depot_distance")


def nn_route(points: np.ndarray, y_low: float, y_high: float) -> tuple[list[tuple[float, float]], float]:
    """Nearest-neighbour tour depot -> points -> depot. Returns (ordered stops incl. depot, length in m)."""
    depot = (0.0, float(y_low))
    path, total, cur = [depot], 0.0, depot
    rem = np.asarray(points, dtype=float).reshape(-1, 2)
    while len(rem):
        d = _dist_to(cur, rem, y_low, y_high)
        i = int(np.argmin(d))
        total += float(d[i])
        cur = (float(rem[i, 0]), float(rem[i, 1]))
        path.append(cur)
        rem = np.delete(rem, i, axis=0)
    total += float(_dist_to(cur, np.array([depot]), y_low, y_high)[0])
    path.append(depot)
    return path, total


def expand_path(path: list[tuple[float, float]], y_low: float, y_high: float) -> list[tuple[float, float]]:
    """Add the cross-aisle corner points so the route can be drawn as it is walked."""
    out = [path[0]]
    for (px, py), (qx, qy) in zip(path[:-1], path[1:]):
        if px != qx:
            low = abs(py - y_low) + abs(qy - y_low)
            high = abs(y_high - py) + abs(y_high - qy)
            yc = y_low if low <= high else y_high
            out += [(px, yc), (qx, yc)]
        out.append((qx, qy))
    return out


# --------------------------------------------------------------------------- simulation
def wave_ids(df: pd.DataFrame, wave_size: int, by_day: bool = False) -> pd.Series:
    """Wave number of every order (chronological; optionally restarting each day)."""
    first = df.drop_duplicates("OrderNumber")[["DATE", "OrderNumber"]].copy()
    if by_day:
        k = first.groupby("DATE").cumcount() // wave_size
        first["wave"] = first["DATE"].astype(str) + "|" + k.astype(str)
    else:
        first["wave"] = (np.arange(len(first)) // wave_size).astype(str)
    return df["OrderNumber"].map(first.set_index("OrderNumber")["wave"])


def simulate(df: pd.DataFrame, pos: pd.DataFrame, wave_size: int, y_low: float, y_high: float,
             by_day: bool = False) -> pd.DataFrame:
    """One row per wave: date, orders, lines and nearest-neighbour walking distance (m)."""
    d = df[["DATE", "OrderNumber", "SKU"]].copy()
    d["wave"] = wave_ids(df, wave_size, by_day).to_numpy()
    xy = pos[["x", "y"]]
    rows = []
    for w, g in d.groupby("wave", sort=False):
        pts = np.unique(xy.loc[g["SKU"].unique()].to_numpy(), axis=0)
        _, length = nn_route(pts, y_low, y_high)
        rows.append((w, g["DATE"].iloc[0], g["OrderNumber"].nunique(), len(g), length))
    return pd.DataFrame(rows, columns=["wave", "DATE", "orders", "lines", "distance_m"])


# --------------------------------------------------------------------------- slotting
def reslot(df: pd.DataFrame, pos: pd.DataFrame, y_low: float, y_high: float, mode: str,
           seed: int = 0) -> pd.DataFrame:
    """Re-assign the SAME set of locations to SKUs. mode = 'abc' (fast movers nearest the depot) | 'random'."""
    lines = df.groupby("SKU").size().sort_values(ascending=False)
    locs = pos.loc[lines.index, ["x", "y"]].to_numpy()
    if mode == "abc":
        d = _dist_to((0.0, float(y_low)), locs, y_low, y_high)
        new = locs[np.argsort(d, kind="stable")]
    else:
        new = locs[np.random.default_rng(seed).permutation(len(locs))]
    return pd.DataFrame(new, index=lines.index, columns=["x", "y"])


def slotting_study(df: pd.DataFrame, wave_size: int, y_low: float, y_high: float, n_random: int = 3) -> dict:
    pos = sku_positions(df)
    cur = simulate(df, pos, wave_size, y_low, y_high)["distance_m"].sum()
    abc_pos = reslot(df, pos, y_low, y_high, "abc")
    abc = simulate(df, abc_pos, wave_size, y_low, y_high)["distance_m"].sum()
    rnd = np.mean([simulate(df, reslot(df, pos, y_low, y_high, "random", s), wave_size, y_low, y_high)
                   ["distance_m"].sum() for s in range(n_random)])
    lines = df.groupby("SKU").size().rename("lines")
    moves = (pos.join(abc_pos, rsuffix="_new").join(lines).sort_values("lines", ascending=False)
                .reset_index().rename(columns={"x": "x_now", "y": "y_now"}))
    moves["moved"] = (moves["x_now"] != moves["x_new"]) | (moves["y_now"] != moves["y_new"])
    return {"current": cur, "abc": abc, "random": rnd, "moves": moves}


# --------------------------------------------------------------------------- labour
def labour_plan(df: pd.DataFrame, wave_size: int, y_low: float, y_high: float, speed: float, wage: float,
                sec_per_line: float, sec_per_wave: float, shift_hours: float, utilisation: float,
                target_lines_per_day: float | None = None) -> pd.DataFrame:
    """Pickers needed per day = (walking + handling hours) / productive hours per picker.

    The sample's daily shape (weekdays, Ramadan, seasons) is kept; target_lines_per_day rescales its volume
    to the real average daily volume (orders, lines, waves and distance scale linearly)."""
    pos = sku_positions(df)
    w = simulate(df, pos, wave_size, y_low, y_high, by_day=True)
    day = (w.groupby("DATE").agg(orders=("orders", "sum"), lines=("lines", "sum"), waves=("wave", "size"),
                                 distance_m=("distance_m", "sum")).reset_index())
    day["DATE"] = pd.to_datetime(day["DATE"], format="%d/%m/%Y")
    day = day.sort_values("DATE").reset_index(drop=True)
    day["scale"] = 1.0 if not target_lines_per_day else target_lines_per_day / day["lines"].mean()
    for c in ("orders", "lines", "waves", "distance_m"):
        day[c] = day[c] * day["scale"]
    day["walk_h"] = day["distance_m"] / speed / 3600
    day["handling_h"] = (day["lines"] * sec_per_line + day["waves"] * sec_per_wave) / 3600
    day["total_h"] = day["walk_h"] + day["handling_h"]
    day["pickers"] = np.ceil(day["total_h"] / (shift_hours * utilisation)).astype(int)
    day["cost_dzd"] = day["pickers"] * shift_hours * wage
    return day


# --------------------------------------------------------------------------- export / database
def build_excel(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Write several DataFrames to an .xlsx in memory (needs openpyxl)."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, frame in sheets.items():
            frame.to_excel(xw, sheet_name=name[:31], index=False)
            ws = xw.sheets[name[:31]]
            for i, col in enumerate(frame.columns, start=1):
                width = max([len(str(col))] + [len(str(v)) for v in frame[col].head(200)]) + 2
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(width, 45)
    return buf.getvalue()


def db_frames(df: pd.DataFrame, sku_master: pd.DataFrame | None, orders: pd.DataFrame | None) -> dict[str, pd.DataFrame]:
    """Tables ready for PostgreSQL: snake_case columns, real dates, numeric x/y."""
    x, y = parse_coord(df["Coord"])
    lines = pd.DataFrame({
        "order_date": pd.to_datetime(df["DATE"], format="%d/%m/%Y").dt.date,
        "order_number": df["OrderNumber"].to_numpy(), "sku": df["SKU"].to_numpy(), "pcs": df["PCS"].to_numpy(),
        "reference_id": df["ReferenceID"].to_numpy(), "location": df["Location"].to_numpy(),
        "alley_number": df["Alley_Number"].to_numpy(), "cell": df["Cellule"].to_numpy(),
        "alley_cell": df["AlleyCell"].to_numpy(), "coord_x": x, "coord_y": y})
    out = {"order_lines": lines}
    if sku_master is not None:
        sx, sy = parse_coord(sku_master["Coord"])
        out["sku_master"] = pd.DataFrame({"sku": sku_master["SKU"], "product_name": sku_master["ProductName"],
                                          "family": sku_master["Family"], "location": sku_master["Location"],
                                          "coord_x": sx, "coord_y": sy})
    if orders is not None:
        out["orders"] = pd.DataFrame({"order_number": orders["OrderNumber"],
                                      "order_date": pd.to_datetime(orders["DATE"], format="%d/%m/%Y").dt.date,
                                      "wilaya": orders["Wilaya"]})
    return out


def make_engine(host: str, port: int, db: str, user: str, password: str):
    """SQLAlchemy engine for PostgreSQL (needs sqlalchemy + psycopg2-binary)."""
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    return create_engine(URL.create("postgresql+psycopg2", username=user, password=password,
                                    host=host, port=port, database=db))


def write_tables(engine, frames: dict[str, pd.DataFrame]) -> dict[str, int]:
    for name, frame in frames.items():
        frame.to_sql(name, engine, if_exists="replace", index=False, chunksize=5000)
    return {n: len(f) for n, f in frames.items()}


def is_safe_select(sql: str) -> bool:
    """Allow a single read-only statement: SELECT or WITH ... SELECT."""
    s = sql.strip().rstrip(";").strip()
    return bool(re.match(r"(?is)^(select|with)\b", s)) and ";" not in s and not re.search(
        r"(?i)\b(insert|update|delete|drop|alter|truncate|create|grant|revoke)\b", s)


def run_select(engine, sql: str) -> pd.DataFrame:
    if not is_safe_select(sql):
        raise ValueError("Only a single SELECT / WITH query is allowed here.")
    from sqlalchemy import text
    with engine.connect() as conn:
        conn.execute(text("SET TRANSACTION READ ONLY"))
        return pd.read_sql_query(text(sql), conn)


SAMPLE_QUERIES = {
    "Orders per wilaya": "SELECT wilaya, COUNT(*) AS orders\nFROM orders\nGROUP BY wilaya\nORDER BY orders DESC;",
    "Top 10 products": ("SELECT s.product_name, COUNT(*) AS lines, SUM(l.pcs) AS units\nFROM order_lines l\n"
                        "JOIN sku_master s ON s.sku = l.sku\nGROUP BY s.product_name\nORDER BY lines DESC\nLIMIT 10;"),
    "Top product family per wilaya": ("SELECT o.wilaya, s.family, COUNT(*) AS lines\nFROM order_lines l\n"
                                      "JOIN orders o ON o.order_number = l.order_number\n"
                                      "JOIN sku_master s ON s.sku = l.sku\nGROUP BY o.wilaya, s.family\n"
                                      "ORDER BY o.wilaya, lines DESC;"),
    "Lines per month": ("SELECT DATE_TRUNC('month', order_date) AS month, COUNT(*) AS lines\nFROM order_lines\n"
                        "GROUP BY 1\nORDER BY 1;"),
}
