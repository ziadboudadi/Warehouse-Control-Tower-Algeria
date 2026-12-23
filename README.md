# Improve Warehouse Productivity using Order Batching with Python 📦

# 🏭 Warehouse Control Tower

### Warehouse Operations Analytics & Decision Support

A data-driven warehouse analytics application designed to simulate, monitor, and optimise warehouse operations through operational analysis, picking optimisation, inventory management, and decision-support tools.

Built by Ziad Boudadi | Supply Chain Management & Analytics

## 📌 Project Overview

Warehouse Control Tower is a Supply Chain Analytics project focused on improving warehouse operational efficiency through data-driven decision-making.

The application combines warehouse simulation, operational analytics, and visualisation to help warehouse planners understand operational performance and evaluate different optimisation strategies.

The project focuses on five main areas:

- Order Batching & Picking Route Optimisation: Comparing order grouping strategies and reducing unnecessary picker travel.
- ABC Slotting: Supporting better warehouse storage allocation based on product movement.
- Labour Planning: Analysing workforce requirements and operational planning.
- Business KPIs: Monitoring warehouse performance through operational indicators.
- Algerian Logistics Network: Exploring logistics operations using a synthetic Algerian dataset.

### Application Preview

\<p align="center">   \<img src="docs/images/dashboard.png" width="100%" alt="Warehouse Control Tower Dashboard"> \</p> \<p align="center">\<em>Figure 1 — Warehouse Control Tower: Main application dashboard.\</em>\</p>

## 🧩 Application Features

| Module                     | Description                                              |
| -------------------------- | -------------------------------------------------------- |
| Order Batching             | Compare different order batching strategies.             |
| Wave Planning              | Simulate picking waves with different wave sizes.        |
| Picking Route Optimisation | Analyse picking sequences and travel distances.          |
| Warehouse Map              | Visualise warehouse locations and layout.                |
| ABC Slotting               | Support storage allocation decisions using ABC analysis. |
| Labour Planning            | Analyse workforce allocation and planning.               |
| Business KPIs              | Monitor operational and business performance.            |
| Logistics Network          | Explore the Algerian logistics network.                  |
| Data Management            | Work with datasets and PostgreSQL integration.           |
| Export                     | Export analytical results.                               |

## 🥇 Experiment 1 — Order Batching & Picking Route Optimisation

### 1. Problem Statement

In a Distribution Centre (DC), order picking can generate significant walking distances, especially when orders are processed individually.

When multiple orders share common storage locations or picking zones, processing them separately creates unnecessary travel and reduces warehouse productivity.

Order batching addresses this problem by combining multiple orders into a single picking wave, allowing operators to collect items more efficiently while reducing total walking distance.

### 2. Warehouse Layout & Picking Locations

To simulate warehouse operations, storage locations are represented using a two-dimensional coordinate system (X, Y).

Each order line is linked to a storage location, allowing the model to calculate the distance between picking points while considering the warehouse aisle layout.

Warehouse layout and storage locations used in the picking simulation.

\<p align="center">   \<img src="docs/images/warehouse-map2.png" width="100%" alt="Warehouse Layout and Picking Locations"> \</p> \<p align="center">\<em>Figure 2 — Warehouse layout and storage locations used in the picking simulation.\</em>\</p>

### 3. Simulation Methodology

The application evaluates the impact of different order batching strategies on picking operations.

Three batching strategies are compared:

- FCFS (First Come, First Served): Orders are grouped according to their arrival sequence.
- Cutoff Daily: Orders are grouped according to daily processing cut-off times.
- Zone Batching: Orders are grouped based on their warehouse picking zones.

For each strategy, the simulation evaluates picking waves and their impact on operational performance.

**Order Batching Simulation**

\<p align="center">
&#x20; \<img src="static/img/batch_function_1.png" width="100%" alt="Order Batching Function 1">
\</p>
\<p align="center">\<em>Figure 3 — Order Batching Function: First implementation.\</em>\</p>

\<p align="center">
&#x20; \<img src="static/img/batch_function_2.png" width="100%" alt="Order Batching Function 2">
\</p>
\<p align="center">\<em>Figure 4 — Order Batching Function: Batch generation process.\</em>\</p>

\<p align="center">
&#x20; \<img src="docs/images/wave-planner1.png" width="100%" alt="Order Batching Simulation">
\</p>
\<p align="center">\<em>Figure 5 — Order batching and wave planning simulation.\</em>\</p>

### 4. Picking Route Optimisation

After creating the picking waves, the model determines the sequence of storage locations to visit.

The objective is to reduce unnecessary movement and minimise the total walking distance required to complete each picking wave.

Picking wave planning and warehouse route visualisation.

\<p align="center">   \<img src="docs/images/wave-planner.png" width="100%" alt="Picking Wave Planning"> \</p> \<p align="center">\<em>Figure 6 — Picking wave planning and warehouse route visualisation.\</em>\</p>

**Wave Picking Animation**

\<p align="center">
&#x20; \<img src="static/img/wave_picking.gif" width="100%" alt="Wave Picking Animation">
\</p>
\<p align="center">\<em>Figure 7 — Wave Picking Animation: Visualisation of the picking process.\</em>\</p>

### 5. Performance Analysis

The simulation compares batching strategies using operational indicators such as:

- Total walking distance.
- Number of picking waves.
- Orders processed per wave.
- Picking efficiency.
- Estimated walking time.

### 6. Objective

Identify the most effective batching strategy for the selected warehouse dataset and operational parameters.

The results help warehouse planners understand how order grouping decisions influence picking efficiency and overall warehouse productivity.

Key takeaway: Better order grouping can reduce unnecessary travel, improve picker utilisation, and support more efficient warehouse operations.

## 🔁 Experiment 2 — ABC Slotting Optimisation

ABC analysis is used to classify products according to their relative importance and movement.

The objective is to support better warehouse storage allocation by identifying high-priority products and considering their placement within the warehouse.

The application includes an ABC slotting module to support inventory classification and storage allocation analysis.

\<p align="center">
&#x20; \<img src="docs/images/slotting.png" width="100%" alt="ABC Slotting Optimisation">
\</p>
\<p align="center">\<em>Figure 8 — ABC Slotting Optimisation.\</em>\</p>

## 👷 Experiment 3 — Labour Planning

Labour planning is essential for balancing workforce availability and warehouse operational requirements.

This module provides analytical support for workforce planning and helps evaluate labour requirements based on operational parameters.

\<p align="center">
&#x20; \<img src="docs/images/labour-planning.png" width="100%" alt="Labour Planning">
\</p>
\<p align="center">\<em>Figure 9 — Labour Planning Module.\</em>\</p>

\<p align="center">
&#x20; \<img src="docs/images/labour-planning1.png" width="100%" alt="Labour Planning Analysis">
\</p>
\<p align="center">\<em>Figure 10 — Labour Planning Analysis.\</em>\</p>

## 📊 Experiment 4 — Business KPIs

Operational performance indicators provide visibility into warehouse efficiency and support data-driven decision-making.

The Business KPIs module provides analytical views of warehouse performance.

\<p align="center">
&#x20; \<img src="docs/images/business-kpis.png" width="100%" alt="Business KPIs Dashboard">
\</p>
\<p align="center">\<em>Figure 11 — Business KPIs Dashboard.\</em>\</p>

\<p align="center">   \<img src="docs/images/business-kpis1.png" width="100%" alt="Business KPIs Analysis"> \</p> \<p align="center">\<em>Figure 12 — Business KPIs Analysis.\</em>\</p>

\<p align="center">   \<img src="docs/images/business-kpis2.png" width="100%" alt="Business KPIs Visualisation"> \</p> \<p align="center">\<em>Figure 13 — Business KPIs Visualisation.\</em>\</p>

## 🌍 Algerian Logistics Network

The project includes a visualisation of a synthetic Algerian logistics network to explore geographical relationships and logistics operations.

\<p align="center">   \<img src="docs/images/network.png" width="100%" alt="Algerian Logistics Network"> \</p> \<p align="center">\<em>Figure 14 — Algerian Logistics Network Visualisation.\</em>\</p>

## 🇩🇿 Synthetic Algerian Dataset

The application uses synthetic data designed to simulate warehouse and logistics operations in an Algerian context.

The dataset includes operational characteristics such as:

- Warehouse order lines.
- Products and SKUs.
- Order information.
- Storage locations.
- Picking locations.
- Warehouse layout parameters.
- Operational and cost assumptions.

The synthetic dataset allows the application to demonstrate analytical methods without representing actual company operational records.

Important: Results obtained from synthetic data are simulation outputs, not verified real-world operational savings.

## 🏗️ Technical Architecture

The project combines data processing, application development, database integration, and containerisation.

### Technology Stack

| Technology     | Purpose                               |
| -------------- | ------------------------------------- |
| Python         | Core programming language             |
| Streamlit      | Interactive application and dashboard |
| FastAPI        | Backend API                           |
| PostgreSQL     | Relational database                   |
| Pandas         | Data manipulation and analysis        |
| NumPy          | Numerical computations                |
| Plotly         | Interactive visualisations            |
| Docker         | Containerisation                      |
| uv             | Python dependency management          |
| pytest         | Automated testing                     |
| GitHub Actions | Continuous integration                |

### Architecture Overview

```text
             Warehouse Dataset
                    |
                    v
             Data Processing
                    |
                    v
             Analytical Engine
                    |
          +---------+---------+
          |         |         |
          v         v         v
       Batching  ABC Slotting Labour Planning
          |         |         |
          +---------+---------+
                    |
                    v
             KPI Calculations
                    |
          +---------+---------+
          |                   |
          v                   v
      Streamlit UI         FastAPI
          |                   |
          +---------+---------+
                    |
                    v
                PostgreSQL
                    |
                    v
             Export & Reporting
```

## 📁 Project Structure

```text
Warehouse-Control-Tower/
│
├── app.py
├── README.md
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── docker-compose.yml
│
├── static/
│   └── img/
│       ├── batch_function_1.png
│       ├── batch_function_2.png
│       └── wave_picking.gif
│
├── docs/
│   └── images/
│       ├── dashboard.png
│       ├── dashboard1.png
│       ├── wave-planner1.png
│       ├── wave-planner.png
│       ├── warehouse-map2.png
│       ├── slotting.png
│       ├── labour-planning.png
│       ├── labour-planning1.png
│       ├── business-kpis.png
│       ├── business-kpis1.png
│       ├── business-kpis2.png
│       ├── network.png
│       └── ziad.jpg
│
└── tests/
```

The structure above describes the main project files and documented image assets. Adjust it if your actual repository contains additional folders or different filenames.

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- Git
- uv
- Docker (optional)

### 1. Clone the Repository

```bash
git clone YOUR_REPOSITORY_URL
cd Warehouse-Control-Tower
```

### 2. Install Dependencies

```bash
uv sync
```

### 3. Run the Application

```bash
uv run streamlit run app.py
```

Open the application in your browser:

```text
http://localhost:8501
```

### Alternative — Docker

Build and run the application using Docker Compose:

```bash
docker compose up --build
```

## 🧪 Testing & Quality Assurance

The project includes automated tests to validate application functionality and analytical logic.

Current test suite: 67 automated tests passing.

Run the tests:

```bash
uv run pytest
```

The test suite helps validate the application and reduce regressions during development.

## 📐 Methodology & Limitations

This project is an analytical and simulation-based decision-support application.

Its results depend on the selected dataset, warehouse layout, simulation parameters, and operational assumptions.

Important considerations:

- Synthetic data is used for demonstration.
- Walking distances depend on the warehouse coordinate system and layout assumptions.
- Estimated walking time depends on the configured picker walking speed.
- Labour cost calculations depend on the configured hourly cost.
- Simulation results should be validated against actual warehouse operational data before being used for real business decisions.

The application is designed to demonstrate how Supply Chain Analytics and operational simulation can support warehouse planning and optimisation.

## 🛣️ Future Improvements

Potential future development areas include:

- More advanced picking route optimisation algorithms.
- Additional order batching strategies.
- Real-time warehouse data integration.
- Advanced inventory optimisation.
- More detailed labour productivity analysis.
- Enhanced API and database integration.
- Additional operational dashboards.

## 📜 License

This project is distributed under the MIT License.

## 👨‍💻 About the Author

**Ziad Boudadi**

Supply Chain Management | Logistics | Data Analytics

Interested in applying Data Analytics, Automation, and AI to improve Supply Chain and Logistics operations.

### Connect With Me

- GitHub: github.com/ziadboudadi
- LinkedIn: Ziad Boudadi
- Portfolio: ziad-boudadi.vercel.app
- Telegram: Ziad Boudadi
- Telegram Bot: Ziad Supply Chain Bot
- Behance: behance.net/ziadboudadi1
- Instagram: @ziad_boudadii

Designed and developed by Ziad Boudadi.
