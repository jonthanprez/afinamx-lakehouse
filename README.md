# AfinaMX-Lakehouse

Modern Data Lakehouse implementing a Medallion Architecture (`Bronze → Silver → Gold`) for multiple revenue streams, designed for $0 USD local parity (MinIO, Airflow 3, PySpark 3.5 + Apache Iceberg, `dbt-spark`) and cloud-native deployment on AWS + Snowflake.

---

## Architecture & Decisions (ADRs)

```mermaid
flowchart LR
    Src["Simulators / Sources"] -->|Ingest| B[("Bronze<br/>MinIO / S3")]
    B -->|"PySpark 3.5 + Iceberg<br/>local / AWS Glue"| S[("Silver<br/>MinIO / S3")]
    S -->|"dbt-spark / dbt-snowflake"| G[("Gold<br/>Analytics / Snowflake")]
    Orch["Apache Airflow 3"] -.->|Orchestrates| Src & B & S & G
```

- **Ingest → Bronze:** Extraction from simulators/sources into S3-compatible Object Storage (`s3a://afinamx-bronze`).
- **Bronze → Silver:** Distributed processing with **PySpark 3.5** and **Apache Iceberg** (`local[*]` locally, **AWS Glue** in production) backed by `s3a://afinamx-silver`.
- **Silver → Gold:** Analytics modeling with **`dbt-spark`** (`method: session`) locally and **`dbt-snowflake`** in production.
- **Orchestration:** **Apache Airflow 3** using an isolated virtual environment (`/opt/airflow/dbt_venv`) and pre-cached JARs to prevent dependency conflicts.

Architecture Decision Records:
- [ADR-001: Deterministic Dependency Management and Quality Tooling (`uv`, `ruff`, `mypy`, `bandit`)](docs/adr/001-dependency-management-and-tooling.md)
- [ADR-002: Hybrid Storage (MinIO/S3) and Isolated Spark + Iceberg + dbt Runtime](docs/adr/002-hybrid-storage-and-isolated-runtime.md)
- [ADR-003: WooCommerce Source — Stateful Simulator, Shared Contracts, and Per-Component Configuration](docs/adr/003-woocommerce-source-simulation-and-ingestion.md)

---

## Local Quickstart

### Prerequisites
- **Docker** & **Docker Compose** (allocate at least 6–8 GB of RAM to run Airflow 3, PostgreSQL, MinIO, and local Spark sessions smoothly).
- **Python 3.12+** and **`uv`** installed on the host.

### 1. Set up Python environment & variables
```bash
make setup
```
This copies [.env.example](.env.example) to `.env` (if missing) and syncs dependencies from [pyproject.toml](pyproject.toml) and [uv.lock](uv.lock).

### 2. Start the container stack
```bash
docker compose up -d --build
```
This builds the custom Airflow image ([docker/Dockerfile.airflow](docker/Dockerfile.airflow)), starts MinIO (`pgsty/silo`) and PostgreSQL 17, initializes the `afinamx-bronze`, `afinamx-silver`, and `afinamx-gold` buckets via `minio-init`, and launches Airflow 3.

Wait ~30–60 seconds for database migrations and `minio-init` to complete (`docker compose ps` should show services as `healthy` or `exited (0)`).

### 3. Local Endpoints
- **Airflow UI:** `http://localhost:8080` (default credentials in `.env.example`: `admin` / `admin`)
- **MinIO Console:** `http://localhost:9001` (default credentials: `admin` / `password123`)
- **MinIO S3 API:** `http://localhost:9000` (from inside Docker: `http://minio:9000`)

---

## Development & Quality Commands

Defined in the [Makefile](Makefile):

```bash
make format       # Auto-fix and format Python code with ruff
make lint         # Check linting and formatting with ruff
make check-types  # Run static type checking with mypy
make security     # Run SAST (bandit) and vulnerability checks (pip-audit)
make test         # Run the test suite with pytest
make ci           # Run lint + check-types + security + test
make clean        # Remove local virtual environment and caches
```

**CI/CD & Branch Workflow:** Work on feature branches and open Pull Requests against `main`. Run `make ci && docker compose config --quiet` before pushing; GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) automatically runs the same checks (`uv sync --frozen`, `make ci`, and Compose validation) on every PR and on merges to `main`.

---

## Layer Index

This README serves as the central hub. As each layer is implemented, its detailed technical documentation will live in its own `README.md`:

| Layer / Module | Responsibility | Documentation | Status |
| :--- | :--- | :--- | :--- |
| **Docker Runtime** | Local stack: Airflow 3, PostgreSQL 17, MinIO, OpenJDK 17, Iceberg/S3A JARs | [docker/](docker/) · [docker-compose.yml](docker-compose.yml) | Active |
| **CI/CD** | Automated quality gates (`ruff`, `mypy`, `bandit`, `pip-audit`, `pytest`) and Compose validation | [.github/workflows/ci.yml](.github/workflows/ci.yml) | Active |
| **Ingest & Simulators** | Data contracts, WooCommerce simulator (FastAPI + Faker), Bronze ingestion | `src/README.md` *(pending)* | Planned |
| **Transformation** | PySpark + Iceberg jobs (Bronze → Silver) and `dbt` models (Silver → Gold) | `transformation/README.md` *(pending)* | Planned |
| **Orchestration** | Apache Airflow 3 DAGs | `orchestration/README.md` *(pending)* | Planned |
| **Cloud Infrastructure** | Terraform for AWS (S3, IAM, Glue) and Snowflake | `infra/README.md` *(pending)* | Planned |
| **Tests** | Unit and integration tests | [tests/](tests/) | Planned |
