"""Business KPIs for the Algerian order-lines dataset (pure pandas, no Streamlit)."""
import pandas as pd

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def compute_kpis(df, sku_master=None, orders=None):
    """Return a dict of KPI tables. sku_master / orders are optional (they add names, families, wilayas)."""
    d = df.copy()
    d["DATE"] = pd.to_datetime(d["DATE"], format="%d/%m/%Y", errors="coerce")
    n_orders = d["OrderNumber"].nunique()
    k = {"summary": {
        "orders": n_orders,
        "lines": len(d),
        "units": int(d["PCS"].sum()),
        "skus": d["SKU"].nunique(),
        "locations": d["Location"].nunique() if "Location" in d else None,
        "lines_per_order": len(d) / n_orders if n_orders else 0.0,
        "units_per_line": d["PCS"].mean(),
        "days": d["DATE"].nunique(),
    }}

    # SKU ranking + ABC (Pareto) classes
    sku = (d.groupby("SKU").agg(lines=("OrderNumber", "size"), units=("PCS", "sum"))
             .sort_values("lines", ascending=False).reset_index())
    if sku_master is not None:
        sku = sku.merge(sku_master[["SKU", "ProductName", "Family"]], on="SKU", how="left")
    sku["cum_pct"] = sku["lines"].cumsum() / sku["lines"].sum() * 100
    sku["abc"] = pd.cut(sku["cum_pct"], [0, 80, 95, 100.001], labels=["A", "B", "C"])
    k["sku"] = sku
    k["pct_skus_for_80"] = (sku["cum_pct"] <= 80).sum() / len(sku) * 100 if len(sku) else 0.0

    # Demand by weekday and by day (seasonality)
    wd = d.groupby(d["DATE"].dt.day_name()).agg(lines=("OrderNumber", "size"), orders=("OrderNumber", "nunique"))
    k["weekday"] = wd.reindex(WEEKDAYS).fillna(0).reset_index().rename(columns={"DATE": "weekday"})
    k["daily"] = d.groupby("DATE").agg(lines=("OrderNumber", "size"), orders=("OrderNumber", "nunique")).reset_index()

    # Lines-per-order distribution
    lpo = d.groupby("OrderNumber").size().value_counts().sort_index()
    k["lines_per_order_dist"] = lpo.rename_axis("lines_in_order").reset_index(name="orders")

    # Wilaya and family breakdowns
    if orders is not None:
        m = d.merge(orders[["OrderNumber", "Wilaya"]], on="OrderNumber", how="left")
        k["wilaya"] = (m.groupby("Wilaya").agg(orders=("OrderNumber", "nunique"), lines=("OrderNumber", "size"),
                                               units=("PCS", "sum"))
                         .sort_values("orders", ascending=False).reset_index())
    if sku_master is not None:
        m = d.merge(sku_master[["SKU", "Family"]], on="SKU", how="left")
        k["family"] = (m.groupby("Family").agg(lines=("OrderNumber", "size"), units=("PCS", "sum"))
                         .sort_values("lines", ascending=False).reset_index())
    return k
