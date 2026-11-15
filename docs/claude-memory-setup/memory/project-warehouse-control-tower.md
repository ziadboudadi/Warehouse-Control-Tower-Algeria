---
name: project-warehouse-control-tower
description: Streamlit warehouse app (batching, slotting, labour, KPIs): modules, decisions and open work
type: project
---

Modules: app.py (UI), features.py (routes, slotting, labour, Excel/PostgreSQL helpers), kpi.py, batching.py
(validation + wave planner), generate_dz_dataset.py (two data profiles), tests/ (pytest), utils/ (original simulations).

Decisions: keep Streamlit for V1. Move to FastAPI + a separate frontend only after real users test V1.
Run with ENABLE_DB_TAB=0 on any public server. UI palette: navy #263b90, cyan #00a9d3, orange #ff7a1a.

**Why:** the logic is pure Python and reusable; the real risks are authentication, HTTPS, backups, data privacy (Law 18-07).

**How to apply:** no public deployment before login and roles exist. Open work by priority: auth and roles, sidebar navigation (UI step 2),
UI translation EN/FR/AR, API layer, OR-Tools routing, order priority/destination columns.
