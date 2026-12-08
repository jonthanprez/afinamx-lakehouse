# ADR-003: WooCommerce Source — Stateful Simulator, Shared Contracts, and Per-Component Configuration

- **Status:** Accepted
- **Date:** 2026-12-08

## Context
The lakehouse ingests e-commerce data from **WooCommerce (REST API v3)** into the Bronze layer. The platform is designed to run in production on the cloud against real WooCommerce stores; in that environment, the ingestion client connects directly to the store's API.

The **WooCommerce simulator** is a local data source that mimics the WooCommerce REST API v3 and the behavior of a real store over time. It is explicitly intended for **local development, automated testing, and realistic demos** at $0 USD, and is **not deployed to production**. To be useful, it must reproduce how a store evolves: a living customer base (new, recurring, churned, and guest buyers), a product catalog with changing prices and stock, orders with lifecycle transitions, and late-arriving updates that exercise incremental extraction (`modified_after`) and Iceberg `MERGE` semantics.

We also need to settle where data contracts and configuration live, so that the simulator (producer) and the ingestion client (consumer) remain decoupled and the same ingestion code works unchanged against both the simulator and a production store.

## Options Considered

### Simulator state
- **Stateless random payloads:** Trivial, but cannot model recurring customers, order lifecycles, or late-arriving updates.
- **Deterministic replay (seed + start date + simulated date):** No files, but any code change silently rewrites the entire generated history, and replaying long periods becomes slow and hard to debug.
- **Persistent state in SQLite (Selected):** The store state simply persists, as in a real shop. Uses the standard-library `sqlite3` (no new dependency), a Docker volume locally, and `:memory:` in tests with the same code path.

### Simulated clock
- **Automatic (wall-clock driven):** Feels "alive" for demos, but makes ingestion tests non-reproducible.
- **Manual advance (Selected):** Time moves only when explicitly requested (e.g., `POST /simulator/advance?days=N`, or an Airflow task), giving full control over what data exists before each ingestion run.

### Contracts location
- **Inside `src/ingest/`:** Would force the simulator to import from the ingestion layer (wrong dependency direction).
- **Shared `src/contracts/`, organized by source (Selected):** Both producer and consumer depend on a neutral module.

### Configuration
- **Single global settings module:** Every component loads unrelated settings and secrets.
- **Per-component configuration with a shared `.env` and prefixes (Selected).**

### Delivery
- **Two large branches (simulator / ingestion):** Fewer PRs, but large and harder to review.
- **Four atomic branches (Selected).**

## Decision
1. **Stateful simulator backed by SQLite:** The engine lives in `src/simulators/woocommerce/` as pure Python with no web framework dependency, split into `config`, `clock`, `customers`, `catalog`, `orders`, `engine`, and `state` modules. A reset command rebuilds the store from the configured seed.
2. **Manual simulated clock:** Each tick (simulated day) performs, in order: customer acquisition and profile updates → order generation → lifecycle transitions of existing orders.
3. **Realistic behavior (all rates configurable):**
   - **Customers:** a growing pool with a configurable new-customer share per tick, Pareto-distributed recurrence (a few loyal buyers generate most orders), churn, guest checkouts (`customer_id = 0`) that may later register with the same email, and profile updates that bump `date_modified_gmt`.
   - **Catalog:** categories, popularity weights, price changes over time (line items keep the price at purchase time), stock depletion, and discontinued products.
   - **Orders:** `pending → processing → completed` transitions, with fractions moving to `cancelled`, `refunded`, or `failed` in later ticks (late-arriving updates); multi-item orders with coupons and shipping whose totals always reconcile.
   - **Temporal patterns (Mexico):** weekday/hour seasonality, payday peaks (*quincena*, 15th and 30th), Hot Sale, and Buen Fin.
   - **Data quality noise:** inconsistent email casing/whitespace, phone formats, missing optional fields, and duplicate customers; disabled by default in tests.
4. **Shared source contracts:** Pydantic v2 models in `src/contracts/woocommerce.py` (`Customer`, `Product`, `Order`, `LineItem`) mirroring the WooCommerce REST API v3 payloads. Contracts are organized **by source**, not by layer; Silver schemas live in the PySpark/Iceberg jobs and Gold contracts in dbt `schema.yml` files.
5. **Per-component configuration:** Each component owns a `config.py` next to its code (`src/simulators/woocommerce/config.py`, `src/ingest/woocommerce/config.py`), loaded from a single `.env` via `pydantic-settings` with dedicated prefixes (`WC_SIM_*`, `WC_API_*`, `S3_*`). A shared `src/common/settings.py` (S3/MinIO) is introduced only when a second component needs it (Bronze landing). dbt and Airflow keep their native configuration (`profiles.yml`, Airflow connections/variables).
6. **Delivery in four branches:**
   1. `feat/woocommerce-contracts-and-sim-engine` — contracts and simulation engine.
   2. `feat/woocommerce-sim-api` — FastAPI layer mimicking `/wp-json/wc/v3/*` (pagination via `page`/`per_page`, `X-WP-Total`/`X-WP-TotalPages` headers, `modified_after`/`after` filters, basic auth) plus the Docker Compose service.
   3. `feat/woocommerce-api-client` — the real ingestion client (auth, pagination, retries/backoff, incremental extraction), identical against the simulator or a production store (only the base URL changes).
   4. `feat/woocommerce-bronze-landing` — raw payloads persisted to `s3a://afinamx-bronze` with partitioning and ingestion metadata.

## Consequences
- **Positive:**
  - Ingestion, Silver deduplication/cleansing, and Gold analytics are exercised against realistic, evolving data at $0 USD.
  - Manual clock and seeded generation make incremental-load scenarios reproducible in tests.
  - The engine is fully testable with plain `pytest`; the API is a thin layer on top.
  - Contracts and configuration have clear ownership, and the ingestion client is production-ready by design.
- **Negative / Trade-offs:**
  - SQLite adds a persistence layer (schema, reset command, Docker volume) compared to purely in-memory generation.
  - Realistic behavior increases simulator scope; rates and patterns must be kept configurable and covered by tests to avoid becoming opaque.
  - Adds `pydantic-settings` as a dependency.
