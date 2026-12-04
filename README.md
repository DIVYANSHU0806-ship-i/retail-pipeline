# 📊 Retail Data Quality & Financial Reconciliation Platform (Project 16)

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-OLAP-FFF000?style=flat-square&logo=duckdb&logoColor=black)](https://duckdb.org/)
[![Apache Parquet](https://img.shields.io/badge/Apache%20Parquet-Zero--Coercion-50ABF1?style=flat-square)](https://parquet.apache.org/)
[![Pytest](https://img.shields.io/badge/Pytest-4%2F4%20Passing-0A9EDC?style=flat-square&logo=pytest&logoColor=white)](https://docs.pytest.org/)

A deterministic, contract-driven **Retail Data Quality & Financial Reconciliation Engine** with an interactive full-stack SaaS Command Center. Built to ingest multi-version retail order batches (`v1` and `v2`), prevent silent data drops, isolate defects, account for UCI `'C'` cancellation returns, and reconcile Gross-to-Net GBP revenue with cryptographic batch idempotency.

---

## ✨ Key Architectural Features

* **Zero-Coercion Parquet Staging:** Raw CSVs are ingested with `all_varchar=True` into immutable Apache Parquet snapshots before type casting so malformed records never fail silently at read time.
* **SHA-256 Batch Idempotency:** Computes a deterministic SHA-256 content digest per batch file; re-submitting identical batches is safely intercepted without duplicate warehouse commits.
* **JSON Schema Contract Evolution (`v1` -> `v2`):** Enforces strict column validation (`contracts/v1.json` rejects unannounced schema drift like `SalesChannel`, while `contracts/v2.json` seamlessly accommodates it).
* **4-Way Mutually Exclusive Row Routing (0 Silent Drops):** Every raw input row is mathematically accounted for across four buckets:
  $$\text{Total Input Rows} \equiv \text{Accepted Sales} + \text{Valid 'C' Returns} + \text{Exact Duplicates} + \text{Quarantined Defects}$$
* **UCI `'C'` Cancellation Semantics:** Invoices prefixed with `'C'` and negative quantities (`Quantity < 0`, `UnitPrice > 0`) are preserved as valid financial returns in `canceled_orders` rather than discarded as corrupt data.
* **Human-in-the-Loop Quarantine Repair & Audit Trail:** Includes automated quarantine repair plus a single-row operator patch workbench (`POST /api/patch-row`) backed by an immutable `repair_audit_log`.
* **Interactive SaaS Control Center (`static/index.html`):**
  * **RBAC & PII Masking:** PBKDF2-SHA256 authentication with **Data Engineer** (full write/repair) and **Compliance Auditor** (read-only, `CustomerID` masked as `MASKED_PII`) roles.
  * **Live Visualizations:** 4-way Sankey flow diagram, Gross-to-Net GBP Waterfall bridge, batch-over-batch comparison, and missing-value rates with **Dark / Light Theme Switcher**.
  * **Live DuckDB SQL Console & CSV/PDF Export:** Run read-only `SELECT` queries directly against warehouse tables, export filtered bucket CSVs, or print executive audit reports.

---

## 🏗️ Project Structure

```text
retail-pipeline/
├── contracts/
│   ├── v1.json                  # Baseline retail schema contract
│   └── v2.json                  # Evolved schema contract (adds SalesChannel)
├── data/
│   └── raw/
│       ├── batch_01_v1.csv      # Sample v1 retail batch
│       └── batch_02_v2.csv      # Sample v2 retail batch with schema evolution
├── docs/
│   └── architecture_and_tradeoffs.md
├── reports/
│   └── audit_evidence.md        # Auto-generated reconciliation & audit proof
├── src/
│   ├── api.py                   # FastAPI REST endpoints & SPA server
│   ├── auth.py                  # PBKDF2-SHA256 authentication & RBAC manager
│   └── pipeline.py              # Core DuckDB + Parquet DQ & reconciliation engine
├── static/
│   └── index.html               # Single-page SaaS UI (Tailwind + Plotly.js)
├── tests/
│   └── test_pipeline.py         # Pytest acceptance & invariant test suite
└── requirements.txt