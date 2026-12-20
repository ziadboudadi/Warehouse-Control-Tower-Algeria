"""PostgreSQL storage (SQLAlchemy 2 Core). The database URL comes from the server settings only."""
import datetime as dt
import uuid

import pandas as pd
from sqlalchemy import (Boolean, Column, Date, DateTime, Float, Index, Integer, MetaData, String, Table, Text,
                        create_engine, delete, insert, select)

from ..utils import frames as fr

metadata = MetaData()
datasets = Table(
    "datasets", metadata,
    Column("id", String(32), primary_key=True), Column("name", String(120), nullable=False),
    Column("source_filename", String(255)), Column("created_at", DateTime, nullable=False),
    Column("y_low", Float, nullable=False), Column("y_high", Float, nullable=False),
    Column("rows_total", Integer), Column("rows_accepted", Integer), Column("rows_rejected", Integer),
    Column("orders_total", Integer), Column("orders_held", Integer),
    Column("has_orders", Boolean, default=False), Column("has_sku_master", Boolean, default=False))
order_lines = Table(
    "order_lines", metadata,
    Column("dataset_id", String(32), nullable=False), Column("line_no", Integer, nullable=False),
    Column("order_date", Date), Column("order_number", String(64)), Column("sku", String(64)),
    Column("pcs", Float), Column("reference_id", String(64)), Column("location", String(64)),
    Column("alley_number", String(32)), Column("cell", Float), Column("alley_cell", String(32)),
    Column("coord_x", Float), Column("coord_y", Float),
    Index("ix_order_lines_dataset_order", "dataset_id", "order_number"))
rejected_lines = Table(
    "rejected_lines", metadata, Column("dataset_id", String(32), nullable=False, index=True),
    Column("csv_line", Integer), Column("reason", String(255)), Column("raw", Text))
sku_master = Table(
    "sku_master", metadata, Column("dataset_id", String(32), nullable=False, index=True),
    Column("sku", String(64)), Column("product_name", String(255)), Column("family", String(120)))
orders = Table(
    "orders", metadata, Column("dataset_id", String(32), nullable=False, index=True),
    Column("order_number", String(64)), Column("order_date", Date), Column("wilaya", String(120)))
CHILD_TABLES = (order_lines, rejected_lines, sku_master, orders)
CHUNK = 1500          # rows x columns per INSERT stays below the SQLite and PostgreSQL parameter limits


def get_engine(url: str):
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    kwargs = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {"pool_pre_ping": True}
    return create_engine(url, **kwargs)


def init_db(engine) -> None:
    metadata.create_all(engine)


def _append(conn, frame: pd.DataFrame, table: Table) -> None:
    if len(frame):
        frame.to_sql(table.name, conn, if_exists="append", index=False, chunksize=CHUNK, method="multi")


def save_dataset(engine, *, name, filename, y_low, y_high, summary, clean, rejected, sku_master_df=None,
                 orders_df=None) -> str:
    """Store a validated dataset in one transaction and return its id."""
    ds_id = uuid.uuid4().hex
    with engine.begin() as conn:
        conn.execute(insert(datasets).values(
            id=ds_id, name=name, source_filename=filename, created_at=dt.datetime.now(dt.timezone.utc).replace(tzinfo=None),
            y_low=y_low, y_high=y_high, rows_total=summary["rows"], rows_accepted=summary["accepted"],
            rows_rejected=summary["rejected"], orders_total=summary["orders_total"], orders_held=summary["orders_held"],
            has_orders=orders_df is not None, has_sku_master=sku_master_df is not None))
        _append(conn, fr.lines_to_db(clean, ds_id), order_lines)
        _append(conn, fr.rejected_to_db(rejected, ds_id), rejected_lines)
        if sku_master_df is not None:
            _append(conn, fr.master_to_db(sku_master_df, ds_id), sku_master)
        if orders_df is not None:
            _append(conn, fr.orders_to_db(orders_df, ds_id), orders)
    return ds_id


def list_datasets(engine) -> list[dict]:
    with engine.connect() as conn:
        return [dict(r._mapping) for r in conn.execute(select(datasets).order_by(datasets.c.created_at.desc()))]


def get_dataset(engine, dataset_id: str):
    with engine.connect() as conn:
        row = conn.execute(select(datasets).where(datasets.c.id == dataset_id)).first()
        return dict(row._mapping) if row else None


def delete_dataset(engine, dataset_id: str) -> bool:
    with engine.begin() as conn:
        for t in CHILD_TABLES:
            conn.execute(delete(t).where(t.c.dataset_id == dataset_id))
        return conn.execute(delete(datasets).where(datasets.c.id == dataset_id)).rowcount > 0


def _read(engine, table: Table, dataset_id: str) -> pd.DataFrame:
    with engine.connect() as conn:
        return pd.read_sql(select(table).where(table.c.dataset_id == dataset_id), conn)


def load_lines(engine, dataset_id: str) -> pd.DataFrame:
    return fr.db_to_lines(_read(engine, order_lines, dataset_id))


def load_master(engine, dataset_id: str):
    db = _read(engine, sku_master, dataset_id)
    return fr.db_to_master(db) if len(db) else None


def load_orders(engine, dataset_id: str):
    db = _read(engine, orders, dataset_id)
    return fr.db_to_orders(db) if len(db) else None


def load_rejected(engine, dataset_id: str, limit: int = 1000) -> pd.DataFrame:
    return _read(engine, rejected_lines, dataset_id).drop(columns=["dataset_id"]).head(limit)
