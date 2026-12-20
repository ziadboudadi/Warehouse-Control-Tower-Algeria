"""Conversions between the app's DataFrames (original column names) and database tables (snake_case)."""
import json

import numpy as np
import pandas as pd

import features as ft

DATE_FORMAT = "%d/%m/%Y"
MASTER_REQUIRED = ["SKU", "ProductName", "Family"]
ORDERS_REQUIRED = ["OrderNumber", "DATE", "Wilaya"]
MAX_REJECTED_STORED = 50_000


def _opt_text(df, name, n, fallback=None):
    if name in df.columns:
        return df[name].astype(str).to_numpy()
    return fallback if fallback is not None else np.full(n, "", dtype=object)


def lines_to_db(df: pd.DataFrame, dataset_id: str) -> pd.DataFrame:
    """Accepted order lines -> rows of the order_lines table (keys stored as text)."""
    n = len(df)
    x, y = ft.parse_coord(df["Coord"])
    sku = df["SKU"].astype(str).to_numpy()
    cell = pd.to_numeric(df["Cellule"], errors="coerce").to_numpy(dtype=float) if "Cellule" in df.columns else np.full(n, np.nan)
    return pd.DataFrame({
        "dataset_id": np.full(n, dataset_id, dtype=object), "line_no": np.arange(n),
        "order_date": pd.to_datetime(df["DATE"], format=DATE_FORMAT).dt.date.to_numpy(),
        "order_number": df["OrderNumber"].astype(str).to_numpy(), "sku": sku,
        "pcs": pd.to_numeric(df["PCS"]).to_numpy(dtype=float),
        "reference_id": _opt_text(df, "ReferenceID", n, fallback=sku), "location": _opt_text(df, "Location", n),
        "alley_number": _opt_text(df, "Alley_Number", n), "cell": cell,
        "alley_cell": _opt_text(df, "AlleyCell", n), "coord_x": x, "coord_y": y})


def db_to_lines(db: pd.DataFrame) -> pd.DataFrame:
    """Rows of the order_lines table -> the DataFrame the logic modules expect (DATE dd/mm/yyyy, Coord "[x, y]")."""
    db = db.sort_values("line_no")
    coords = [f"[{float(x)}, {float(y)}]" for x, y in zip(db["coord_x"], db["coord_y"])]
    return pd.DataFrame({
        "DATE": pd.to_datetime(db["order_date"]).dt.strftime(DATE_FORMAT).to_numpy(),
        "OrderNumber": db["order_number"].to_numpy(), "SKU": db["sku"].to_numpy(), "PCS": db["pcs"].to_numpy(),
        "ReferenceID": db["reference_id"].to_numpy(), "Location": db["location"].to_numpy(),
        "Alley_Number": db["alley_number"].to_numpy(), "Cellule": db["cell"].to_numpy(),
        "Coord": coords, "AlleyCell": db["alley_cell"].to_numpy()}).reset_index(drop=True)


def master_to_db(master: pd.DataFrame, dataset_id: str) -> pd.DataFrame:
    n = len(master)
    return pd.DataFrame({"dataset_id": np.full(n, dataset_id, dtype=object), "sku": master["SKU"].astype(str).to_numpy(),
                         "product_name": master["ProductName"].astype(str).to_numpy(),
                         "family": master["Family"].astype(str).to_numpy()})


def db_to_master(db: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"SKU": db["sku"].to_numpy(), "ProductName": db["product_name"].to_numpy(),
                         "Family": db["family"].to_numpy()})


def orders_to_db(orders: pd.DataFrame, dataset_id: str) -> pd.DataFrame:
    n = len(orders)
    return pd.DataFrame({"dataset_id": np.full(n, dataset_id, dtype=object),
                         "order_number": orders["OrderNumber"].astype(str).to_numpy(),
                         "order_date": pd.to_datetime(orders["DATE"], format=DATE_FORMAT).dt.date.to_numpy(),
                         "wilaya": orders["Wilaya"].astype(str).to_numpy()})


def db_to_orders(db: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"OrderNumber": db["order_number"].to_numpy(),
                         "DATE": pd.to_datetime(db["order_date"]).dt.strftime(DATE_FORMAT).to_numpy(),
                         "Wilaya": db["wilaya"].to_numpy()})


def rejected_to_db(rejected: pd.DataFrame, dataset_id: str) -> pd.DataFrame:
    """Rejected lines kept for audit (first MAX_REJECTED_STORED), the raw row stored as JSON text."""
    r = rejected.head(MAX_REJECTED_STORED)
    raw = [json.dumps(row, ensure_ascii=False) for row in r.drop(columns=["csv_line", "reason"]).astype(str).to_dict("records")]
    return pd.DataFrame({"dataset_id": np.full(len(r), dataset_id, dtype=object), "csv_line": r["csv_line"].to_numpy(),
                         "reason": r["reason"].to_numpy(), "raw": raw})


def validate_companions(master, orders) -> list[str]:
    """Problems with the optional sku_master / orders files (empty list = usable)."""
    errors = []
    if master is not None:
        errors += [f"sku_master is missing column: {c}" for c in MASTER_REQUIRED if c not in master.columns]
    if orders is not None:
        missing = [c for c in ORDERS_REQUIRED if c not in orders.columns]
        errors += [f"orders is missing column: {c}" for c in missing]
        if not missing and pd.to_datetime(orders["DATE"], format=DATE_FORMAT, errors="coerce").isna().any():
            errors.append("orders has DATE values that are not dd/mm/yyyy")
    return errors
