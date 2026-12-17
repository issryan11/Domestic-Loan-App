# TCS Sovereign Microfinance & Treasury Core

An institutional microfinance, credit origination, double-entry general ledger, and maker-checker governance platform built with **FastAPI**, **SQLAlchemy 2.0**, and **PostgreSQL 16**, featuring the **TCS Sovereign** blue design system.

---

## Key Capabilities

- **TCS Sovereign Blue Design System:** Signature Deep Sovereign Navy (`#0A2342` / `#0F2D52`), Electric Sapphire (`#2D7FF9` / `#1A69D5`), and Soft Ice Blue (`#EDF4FF`) surfaces paired with `Plus Jakarta Sans` UI typography, `JetBrains Mono` tabular numerics, and enhanced Tom Select dropdown controls.
- **Role-Based Governance & Maker-Checker Controls:** 9 institutional roles (`Admin`, `BranchManager`, `RelationshipOfficer`, `CreditOfficer`, `Checker`, `Approver`, `Cashier`, `Merchant`, `Debtor`) with dual-control approval queues for financial postings and identity/KYC changes.
- **Credit Facility Origination Pipeline (`/facilities`):** End-to-end credit application capture, underwriting review, and Credit Committee sanctioning workflow.
- **Atomic Double-Entry General Ledger (`/accounting`):** Cashier vaults, Merchant/Debtor credit lines, GL control accounts, amortization schedules, collateral uploads (`.pdf`, `.doc`, `.docx`), voucher amendments, and contra-entry reversals.
- **Dynamic KYC Parameterization (`/admin/parameterization`):** Runtime field visibility and mandatory stage rules across Maker, Checker, and Approver views without code changes.
- **Regulatory Exports (`/reports` & `/api/v1/reports/export`):** Formatted **PDF**, **Excel (`.xlsx`)**, and **CSV** extracts.
- **Full REST API (`/api/v1/*` & `/docs`):** JWT Bearer authentication + interactive OpenAPI documentation.

---

## Development Setup & Startup Guide

### Prerequisites

- **Python 3.11 – 3.13** (or [`uv`](https://docs.astral.sh/uv/), which can download Python 3.12 automatically)
- **Docker** & **Docker Compose** (for running PostgreSQL 16 locally, or an existing local PostgreSQL instance)

---

### Step 1 — Navigate to the FastAPI Project & Create `.env`

From the repository root:

```bash
cd fastapi_app
cp .env.example .env
```

> **Note:** Setting `APP_ENV=development` in `.env` enables the **Sandbox Operator Quick-Fill** panel on the `/auth/login` screen for one-click role switching during development.

---

### Step 2 — Start PostgreSQL 16

Start the dedicated PostgreSQL container via Docker Compose:

```bash
docker compose up -d
```

Verify that PostgreSQL is healthy and accepting connections:

```bash
docker compose ps
```

> **Why port `5433`?** `docker-compose.yml` maps host port **`5433` → `5432`** so it never conflicts with an existing local PostgreSQL server running on `5432`. If you prefer to use your own local PostgreSQL instance instead of Docker, update `DATABASE_URL` in `.env` accordingly.

---

### Step 3 — Set Up the Python Virtual Environment

#### Option A: Using `uv` (Recommended — Fastest)

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

#### Option B: Using Standard `venv` + `pip`

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

---

### Step 4 — Start the FastAPI Development Server

Run Uvicorn with `--reload` enabled so Python and template edits hot-reload automatically:

```bash
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

*(If you activated the virtual environment in your shell with `source .venv/bin/activate`, you can simply run `uvicorn app.main:app --reload --port 8000`.)*

On first startup, the application lifespan hook automatically:
1. Creates all PostgreSQL tables via SQLAlchemy (`Base.metadata.create_all`).
2. Seeds all 9 institutional roles, KYC parameterization fields, GL control accounts (`GL-1000`, `GL-2100`, `GL-4100`), sandbox operator accounts, sample credit facilities, and baseline ledger entries.

---

## Local Development URLs

| Surface | URL | Description |
| --- | --- | --- |
| **Web Portal (Dashboard)** | http://localhost:8000 | Executive Command Deck |
| **Operator Sign-In** | http://localhost:8000/auth/login | Split-screen login + Dev Quick-Fill |
| **Operator Enrollment** | http://localhost:8000/auth/register | Self-service operator registration |
| **Swagger UI (OpenAPI)** | http://localhost:8000/docs | Interactive REST API v1 explorer |
| **ReDoc** | http://localhost:8000/redoc | Alternative API reference docs |
| **Health Check** | http://localhost:8000/health | JSON service & database status |

---

## Seeded Sandbox Credentials

| Role | Email | Password | Notes |
| --- | --- | --- | --- |
| **System Administrator** | `admin@tcs.local` | `Admin@123` | Full governance, parameterization, GL & approval access |
| **Cashier Vault Desk** | `cashier1@tcs.local` | `Password@123` | Seeded with `GMD 250,000.00` initial vault liquidity |
| **Merchant Counterparty** | `merchant1@tcs.local` | `Password@123` | Commercial merchant credit facility view |
| **Debtor Counterparty** | `debtor1@tcs.local` | `Password@123` | Agribusiness credit facility & arrears view |
| **Senior Credit Officer** | `officer1@tcs.local` | `Password@123` | Credit facility origination & underwriting access |

---

## Environment Variables Reference

| Variable | Default | Description |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://tcs_admin:tcs_sovereign_pg@127.0.0.1:5433/tcs_microfinance` | SQLAlchemy 2.0 PostgreSQL connection string |
| `SECRET_KEY` | `tcs-sovereign-institutional-vault-secret-key-...` | Signing key for JWT tokens and flash session cookies |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Default JWT / workstation session lifetime (8 hours) |
| `APP_ENV` | `development` | Set to `development` to show Sandbox Quick-Fill on login |
| `CURRENCY_CODE` | `GMD` | Display currency code across ledgers, selects, and exports |

---

## Useful Development Commands

```bash
# Tail PostgreSQL container logs
docker compose logs -f postgres

# Stop PostgreSQL (preserving data volume)
docker compose stop

# Reset the development database completely (wipes volume & re-seeds on next app start)
docker compose down -v && docker compose up -d

# Obtain a JWT Bearer token for testing REST API v1 via curl
curl -X POST http://localhost:8000/api/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@tcs.local", "password": "Admin@123"}'
```

---

## Project Structure

```text
fastapi_app/
├── .env.example              # Sample development environment variables
├── docker-compose.yml        # PostgreSQL 16 container configuration (port 5433 -> 5432)
├── pyproject.toml            # Project metadata & dependencies
├── requirements.txt          # Pip-compatible dependency list
└── app/
    ├── main.py               # FastAPI entrypoint, middleware, static mounts & lifespan seeding
    ├── config.py             # Pydantic Settings configuration
    ├── database.py           # SQLAlchemy 2.0 engine & session factory
    ├── models.py             # ORM models (Users, Roles, Accounts, Ledger, Facilities, Approvals, KYC)
    ├── schemas.py            # Pydantic v2 REST API schemas
    ├── security.py           # Bcrypt hashing, JWT auth, RBAC guards & session flash helpers
    ├── seed.py               # Idempotent database bootstrapper
    ├── templating.py         # Jinja2 environment & currency/date filters
    ├── routers/              # REST API (/api/v1/*) and Web UI route controllers
    ├── services/             # Double-entry accounting & CSV/Excel/PDF export engines
    ├── static/               # TCS Sovereign CSS, interactive JS & local Bootstrap/Tom Select assets
    └── templates/            # Jinja2 HTML templates
```
