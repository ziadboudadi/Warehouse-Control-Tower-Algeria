"""HTTP layer: authentication, loading data, calling services.py, mapping errors. No business logic here."""
import io

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import text

from algorithms import batching as bt
from ..services import storage, warehouse as services
from ..schemas.requests import ExportRequest, LabourRequest, PlanRequest, SlottingRequest, WaveSimRequest
from ..security.api_keys import verify_key
from ..utils import frames
from ..utils.serialize import to_jsonable

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def require_api_key(request: Request, x_api_key: str | None = Header(default=None)) -> None:
    keys = request.app.state.settings.api_keys
    if not keys:                                     # fail closed: a server without keys serves nothing
        raise HTTPException(503, "API keys are not configured on the server")
    if not verify_key(x_api_key, keys):
        raise HTTPException(401, "Invalid or missing API key", headers={"WWW-Authenticate": "ApiKey"})


router = APIRouter(prefix="/v1", dependencies=[Depends(require_api_key)])
public = APIRouter()


def _engine(request: Request):
    return request.app.state.engine


def _dataset(request: Request, dataset_id: str) -> dict:
    ds = storage.get_dataset(_engine(request), dataset_id)
    if ds is None:
        raise HTTPException(404, "Dataset not found")
    return ds


def _read_csv(upload: UploadFile, settings, label: str) -> pd.DataFrame:
    limit = settings.max_upload_mb * 1024 * 1024
    raw = upload.file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, f"{label} is larger than {settings.max_upload_mb} MB")
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception:
        raise HTTPException(400, f"{label} is not a readable CSV file")
    if len(df) > settings.max_rows:
        raise HTTPException(413, f"{label} has more than {settings.max_rows:,} rows")
    return df


def _run(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ValueError as e:                          # parameter problems detected by the logic modules
        raise HTTPException(422, str(e))


@public.get("/health")
def health(request: Request):
    try:
        with _engine(request).connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ok"}
    except Exception:
        return JSONResponse({"status": "degraded", "database": "unavailable"}, status_code=503)


@router.post("/datasets", status_code=201)
def create_dataset(request: Request, name: str = Form(..., min_length=1, max_length=120), y_low: float = Form(5.5),
                   y_high: float = Form(105.0), lines: UploadFile = File(...), orders: UploadFile | None = File(None),
                   sku_master: UploadFile | None = File(None)):
    """Upload order lines (required) and optional orders / sku_master files. The lines are validated first."""
    if y_low < 0 or y_high <= y_low:
        raise HTTPException(422, "y_high must be greater than y_low, and y_low must not be negative")
    settings = request.app.state.settings
    df = _read_csv(lines, settings, "lines file")
    validation = bt.validate_orderlines(df, y_low, y_high)
    if validation["errors"]:
        raise HTTPException(400, {"message": "The lines file cannot be used", "errors": validation["errors"]})
    if validation["summary"]["accepted"] == 0:
        raise HTTPException(400, {"message": "No valid lines", "reasons": validation["summary"]["reasons"]})
    orders_df = _read_csv(orders, settings, "orders file") if orders is not None else None
    master_df = _read_csv(sku_master, settings, "sku_master file") if sku_master is not None else None
    problems = frames.validate_companions(master_df, orders_df)
    if problems:
        raise HTTPException(400, {"message": "A companion file cannot be used", "errors": problems})
    ds_id = storage.save_dataset(_engine(request), name=name, filename=lines.filename or "", y_low=y_low, y_high=y_high,
                                 summary=validation["summary"], clean=validation["clean"], rejected=validation["rejected"],
                                 sku_master_df=master_df, orders_df=orders_df)
    return to_jsonable({"id": ds_id, "name": name, "validation": validation["summary"],
                        "warnings": validation["warnings"], "has_orders": orders_df is not None,
                        "has_sku_master": master_df is not None})


@router.get("/datasets")
def list_datasets(request: Request):
    return to_jsonable(storage.list_datasets(_engine(request)))


@router.get("/datasets/{dataset_id}")
def get_dataset(request: Request, dataset_id: str):
    return to_jsonable(_dataset(request, dataset_id))


@router.delete("/datasets/{dataset_id}", status_code=204)
def delete_dataset(request: Request, dataset_id: str):
    if not storage.delete_dataset(_engine(request), dataset_id):
        raise HTTPException(404, "Dataset not found")
    return Response(status_code=204)


@router.get("/datasets/{dataset_id}/rejected")
def rejected_lines(request: Request, dataset_id: str, limit: int = Query(100, ge=1, le=1000)):
    _dataset(request, dataset_id)
    return to_jsonable(storage.load_rejected(_engine(request), dataset_id, limit))


@router.get("/datasets/{dataset_id}/kpis")
def kpis(request: Request, dataset_id: str, families: list[str] = Query(default=[]), wilayas: list[str] = Query(default=[])):
    _dataset(request, dataset_id)
    e = _engine(request)
    return _run(services.kpis_payload, storage.load_lines(e, dataset_id), storage.load_master(e, dataset_id),
                storage.load_orders(e, dataset_id), families, wilayas)


@router.post("/datasets/{dataset_id}/simulations/waves")
def simulate_waves(request: Request, dataset_id: str, body: WaveSimRequest):
    ds = _dataset(request, dataset_id)
    return _run(services.waves_payload, storage.load_lines(_engine(request), dataset_id), ds["y_low"], ds["y_high"],
                body.n_min, body.n_max)


@router.post("/datasets/{dataset_id}/plans")
def plans(request: Request, dataset_id: str, body: PlanRequest):
    ds = _dataset(request, dataset_id)
    res = _run(services.plan, storage.load_lines(_engine(request), dataset_id), body.model_dump(), ds["y_low"], ds["y_high"])
    return services.plans_payload(res, body.include_assignments)


@router.post("/datasets/{dataset_id}/plans/export")
def export_plan(request: Request, dataset_id: str, body: ExportRequest):
    ds = _dataset(request, dataset_id)
    e = _engine(request)
    params = body.model_dump(exclude={"include_assignments"})
    res = _run(services.plan, storage.load_lines(e, dataset_id), params, ds["y_low"], ds["y_high"])
    data = services.export_bytes(body.strategy, res, ds, storage.load_rejected(e, dataset_id, 50_000),
                                 {"dataset": ds["name"], **{k: str(v) for k, v in params.items()}})
    return Response(data, media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="wave_plan_{body.strategy}.xlsx"'})


@router.post("/datasets/{dataset_id}/slotting")
def slotting(request: Request, dataset_id: str, body: SlottingRequest):
    ds = _dataset(request, dataset_id)
    return _run(services.slotting_payload, storage.load_lines(_engine(request), dataset_id), body.wave_orders,
                ds["y_low"], ds["y_high"])


@router.post("/datasets/{dataset_id}/labour")
def labour(request: Request, dataset_id: str, body: LabourRequest):
    ds = _dataset(request, dataset_id)
    return _run(services.labour_payload, storage.load_lines(_engine(request), dataset_id), body.model_dump(),
                ds["y_low"], ds["y_high"])
