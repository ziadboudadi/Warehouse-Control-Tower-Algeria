"""App factory. Run with: uvicorn api.main:create_app --factory"""
import logging

from fastapi import FastAPI

from .api import routes
from .config.settings import Settings
from .services import storage

log = logging.getLogger("api")


def create_app(settings: Settings | None = None, engine=None) -> FastAPI:
    s = settings or Settings.from_env()
    app = FastAPI(title="Warehouse Control Tower API", version="1.0.0",
                  docs_url="/docs" if s.enable_docs else None, redoc_url=None,
                  openapi_url="/openapi.json" if s.enable_docs else None)
    app.state.settings = s
    app.state.engine = engine or storage.get_engine(s.database_url)
    storage.init_db(app.state.engine)
    if s.weak_keys():
        log.warning("At least one API key is shorter than 16 characters: use longer random keys.")
    app.include_router(routes.public)
    app.include_router(routes.router)
    return app
