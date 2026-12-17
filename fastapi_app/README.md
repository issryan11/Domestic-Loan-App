# TCS Sovereign Microfinance & Treasury Core

An institutional-grade microfinance, credit origination, double-entry general ledger, and maker-checker governance platform built with **FastAPI**, **SQLAlchemy 2.0**, and **PostgreSQL 16**, featuring the **TCS Sovereign** design system.

## Key Capabilities

- **TCS Sovereign Design System:** Deep Sovereign Navy (`#0A1E38` / `#0F2D52`), Electric Sapphire (`#2D7FF9`), and Brushed Champagne Gold (`#C69A45`) micro-accents paired with `Plus Jakarta Sans` UI typography and `JetBrains Mono` tabular numerics.
- **Role-Based Governance & Maker-Checker Controls:** 9 institutional roles (`Admin`, `BranchManager`, `RelationshipOfficer`, `CreditOfficer`, `Checker`, `Approver`, `Cashier`, `Merchant`, `Debtor`) with dual-control queues for transactions and identity/KYC changes.
- **Credit Facility Origination Pipeline (`/facilities`):** End-to-end origination and Credit Committee sanctioning workflow.
- **Atomic Double-Entry General Ledger (`/accounting`):** Cashier vaults, Merchant/Debtor credit lines, GL control accounts, amortization schedules, collateral uploads, voucher edits, and contra-entry reversals.
- **Dynamic KYC Parameterization (`/admin/parameterization`):** Runtime field visibility and mandatory stage rules without code changes.
- **Regulatory Exports (`/reports` & `/api/v1/reports/export`):** Branded **PDF**, **Excel (`.xlsx`)**, and **CSV** extracts.
- **Full REST API (`/api/v1/*` & `/docs`):** JWT Bearer authentication + interactive OpenAPI documentation.

## Seeded Sandbox Credentials

| Role | Email | Password |
| --- | --- | --- |
| **System Administrator** | `admin@tcs.local` | `Admin@123` |
| **Cashier Vault Desk** | `cashier1@tcs.local` | `Password@123` |
| **Merchant Counterparty** | `merchant1@tcs.local` | `Password@123` |
| **Debtor Counterparty** | `debtor1@tcs.local` | `Password@123` |
| **Senior Credit Officer** | `officer1@tcs.local` | `Password@123` |

## Run Locally

```bash
cd fastapi_app

# 1. Start PostgreSQL 16 (maps host port 5433 -> container 5432)
docker compose up -d

# 2. Install dependencies & launch FastAPI on http://localhost:8000
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
