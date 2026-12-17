# FulfillInventory

**Predictive inventory optimization and intelligent order fulfillment**

A local decision-support prototype combining machine learning, graph algorithms, priority scheduling and transactional inventory management. Built for a simulated three-warehouse retail network using synthetic sales data; not affiliated with Amazon.

![Python](https://img.shields.io/badge/Python-3.14-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-REST-009688) ![SQLite](https://img.shields.io/badge/SQLite-persistence-003B57) ![scikit-learn](https://img.shields.io/badge/scikit--learn-Random%20Forest-orange)

## Overview

FulfillInventory forecasts product demand, recommends replenishment, and allocates orders to the nearest warehouse with sufficient stock. It records the reasons behind each allocation and lets operators explore demand surges without changing inventory.

![Operations overview](docs/screenshots/overview.png)

## Key capabilities

- Seven-day demand forecasts using Random Forest regression.
- Stockout indicators, demand coverage and safety-stock recommendations.
- Weighted graph routing with Dijkstra's algorithm and heap-based order scheduling.
- Atomic stock deductions, cancellation with stock restoration, and persistent allocation explanations.
- Searchable warehouse inventory, order filters and interactive delivery network.
- Read-only what-if planning for demand changes and safety-stock levels.
- REST APIs with Swagger documentation and automated regression tests.

## Fulfillment example

An order for 50 keyboards to North cannot be fulfilled locally (40 units available). East has 55 units and is 21 km away via Central; South has 70 units but is 27 km away. The engine selects East. Compared with the direct East–North edge (24 km), the optimized path saves 3 km (12.5%) in this example.

![Allocation decision and optimized route](docs/screenshots/delivery-network.png)

## Architecture

```mermaid
flowchart TD
    UI[HTML CSS JavaScript dashboard] --> API[FastAPI REST API]
    API --> F[Forecast service]
    API --> E[Fulfillment engine]
    API --> S[Read-only scenario planner]
    S --> F
    S --> E
    E --> Q[Priority min heap]
    E --> G[Dijkstra weighted graph]
    E --> DB[(SQLite stock and orders)]
    E --> L[RLock and transactions]
    F --> M[Random Forest model]
    D[Synthetic sales CSV] --> T[Training and chronological evaluation]
    T --> M
```

## Technology stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Machine learning | scikit-learn, pandas, NumPy, joblib |
| Persistence | SQLite |
| Frontend | HTML, CSS, JavaScript, SVG |
| Testing | pytest, FastAPI TestClient |

## Algorithms and engineering decisions

**Routing:** Dijkstra computes shortest distances from the destination in an undirected, nonnegative weighted graph. The closest eligible warehouse is chosen greedily; ties are resolved by warehouse name. Standard heap-based Dijkstra is approximately O((V+E) log V); this implementation also copies complete paths, adding overhead.

**Scheduling:** Pending orders are heapified using `(priority, order_id, order)`. Priority 1 is urgent, 2 standard, 3 low. Equal priorities follow insertion order by ID. Heap construction is O(n), extraction O(log n), and batch scheduling O(n log n), excluding routing and database work.

**Consistency:** `threading.RLock` serializes operations within an engine instance. SQLite `BEGIN IMMEDIATE` protects writes across connections. Allocation, stock deduction and order status changes are committed together or rolled back. Cancellation restores stock once for fulfilled orders. This is serialized transaction processing, not a parallel worker pool.

**Auditability:** Candidate stock, distance, route and selection reason are stored as JSON in the order at allocation time. Legacy orders may lack this snapshot.

## Demand forecasting and evaluation

The seeded dataset contains 720 synthetic daily sales records across three products. The model uses product code, day index and synthetic weekly cycle (`day % 7`), with 80 trees and maximum depth 10. Training uses days 0–199 (600 records); testing uses days 200–239 (120 records). Forecasts cover days 240–246.

| Metric | Recorded demo result |
|---|---:|
| Historical-mean baseline MAE | 5.481 units |
| Random Forest MAE | 1.848 units |
| RMSE | 2.336 units |
| MAE reduction vs baseline | 66.3% |

These are chronological holdout results on synthetic data, not real-world accuracy. Retraining with different dependency versions may change results.

![Model evaluation](docs/screenshots/model-performance.png)

Replenishment = max(0, forecast demand + safety buffer − available stock). The overview uses a rounded 20% buffer; scenario calculations round upward. Risk labels are rule-based, not calibrated probabilities.

## Screenshots

<details><summary>Demand forecasting</summary>

![Demand forecast](docs/screenshots/demand-forecast.png)

</details>
<details><summary>Order management and activity</summary>

![Order management](docs/screenshots/order-management.png)
![Order activity](docs/screenshots/order-activity.png)

</details>
<details><summary>Warehouse inventory</summary>

![Warehouse inventory](docs/screenshots/warehouse-inventory.png)

</details>
<details><summary>What-if demand simulation</summary>

![Scenario planner](docs/screenshots/what-if.png)

</details>

## Run locally on Windows

Use Python 3.14.5 (the demonstrated local runtime). Clone this repository or download its source, then open the project root in PowerShell.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe forecast.py
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

The `data/` directory must exist before training (create it with `New-Item -ItemType Directory -Force data` if missing). Training generates the local model artifact, dataset and metrics. The model is deliberately excluded from Git to avoid cross-version serialization problems. SQLite creates the runtime database automatically. Open [dashboard](http://127.0.0.1:8000) or [Swagger UI](http://127.0.0.1:8000/docs). Stop with Ctrl+C.

## API reference

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/state` | Stock, orders, forecasts, metrics and network |
| POST | `/api/orders` | Create a pending order |
| POST | `/api/process` | Process pending orders by priority |
| POST | `/api/orders/{oid}/cancel` | Cancel order and restore stock if fulfilled |
| POST | `/api/restock` | Add stock to a warehouse |
| GET | `/api/simulate?surge=30&safety=20` | Read-only scenario calculation |

Example order body:

```json
{"product":"P2","qty":50,"destination":"North","priority":1}
```

Restock body: `{"warehouse":"North","product":"P1","qty":20}`. Product IDs P1/P2/P3 correspond to headphones, keyboards and mice. Scenario demand changes range from -50% to +200%; safety stock from 0% to 100%.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

The version 2.0 suite contains ten tests covering routing, priority scheduling, cancellation, insufficient stock, concurrency, forecasting, API integration, migration and allocation snapshots/scenarios. Run locally to verify your environment. To avoid duplicate test collection, keep only one project root.

## Repository structure

```text
app.py                 REST API and scenario planner
engine.py              Routing, scheduling, transactions
forecast.py            Dataset generation, training, inference
requirements.txt       Python dependencies
static/                Dashboard HTML and JavaScript
data/                  Synthetic CSV and evaluation metrics
tests/                 Automated tests
docs/screenshots/      Actual application screenshots
```

## Limitations and future work

- Synthetic data and fixed forecast horizon; no live sales ingestion.
- Random Forest has limited trend extrapolation; compare with seasonal baselines in future.
- Greedy single-warehouse allocation; no split shipments or global optimization.
- SQLite serializes writes; a larger system could use PostgreSQL and durable worker queues.
- No authentication, real carriers, payment processing or production deployment.
- Cancellation assumes no physical shipment; unfulfilled orders must be recreated to retry.

## Live Deployment

FulfillInventory is deployed on Render and accessible online.

- Live Application: https://fulfillinventory.onrender.com
- API Documentation: https://fulfillinventory.onrender.com/docs

### Deployment Limitations

- Free-tier hosting may experience cold starts.
- SQLite data may reset when the instance restarts.
- Forecasting uses synthetic historical sales data.
- This project is a functional prototype, not a
  production-scale fulfillment system.
  
The normal forecast and scenario planner use different buffer rounding rules, so a zero-surge scenario may differ by one unit per product.

This is an AI-assisted educational software engineering prototype. The screenshots show a local demonstration, not production operations.
