# Database migrations

The existing PostgreSQL schema is currently created by `backend.services.storage.init_db`.
Add an Alembic baseline migration that reproduces that schema before disabling runtime `create_all`.
