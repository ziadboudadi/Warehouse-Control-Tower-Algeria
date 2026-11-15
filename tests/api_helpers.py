"""Shared builders for the API tests: small valid datasets plus optional orders / sku_master companions."""
import pandas as pd

from test_batching import make_lines

WILAYAS = ["Alger", "Oran", "Setif"]


def make_master(lines: pd.DataFrame) -> pd.DataFrame:
    skus = sorted(lines["SKU"].unique())
    return pd.DataFrame({"SKU": skus, "ProductName": [f"Product {s}" for s in skus],
                         "Family": ["Froid" if i % 2 == 0 else "Lavage" for i in range(len(skus))]})


def make_orders(lines: pd.DataFrame) -> pd.DataFrame:
    o = lines.drop_duplicates("OrderNumber")[["OrderNumber", "DATE"]].reset_index(drop=True)
    o["Wilaya"] = [WILAYAS[i % 3] for i in range(len(o))]
    return o


__all__ = ["make_lines", "make_master", "make_orders"]
