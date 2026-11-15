---
name: project-data-and-assumptions
description: The data is synthetic; list of assumptions that must be replaced with real values
type: project
---

Datasets: df_lines_dz.csv (Algerian food) and df_lines_brandt_setif.csv (Brandt appliances), with sku_master_* and orders_* companions.
Schema: DATE (dd/mm/yyyy), OrderNumber, SKU, PCS, ReferenceID, Location, Alley_Number, Cellule, Coord "[x, y]", AlleyCell.

Assumptions: Setif picking zone 24 alleys x 100 cells (y 5.5-105 m); picker cost 175 DZD/h (SNMG 24,000 DZD, employer contributions about 26%);
walking speed 0.8 m/s; 500,000 order lines per year; handling 30 s per line and 120 s per wave; routes = nearest-neighbour heuristic.

**Why:** no public order-line data exists for Numilog or other leaders.

**How to apply:** always label results as synthetic; replace the assumptions with the client's measurements before presenting numbers.
