# System Architecture & Engineering Trade-Offs (Project 16)

## 1. Pipeline Architecture Diagram

```mermaid
flowchart TD
    A[Raw CSV Source + SHA-256 Manifest] --> B[DuckDB Raw Staging: all_varchar=True]
    B --> C[Parquet Staging: raw_staged.parquet]
    B --> D{Schema Contract Gate: v1 / v2}
    D -- Schema Violation --> E[Fail Fast with Explicit Contract Error]
    D -- Valid Schema --> F[Missing-Value Rate Profiler]
    D -- Valid Schema --> G{4-Way Mutually Exclusive DQ Engine}
    G --> H[Duplicate Orders]
    G --> I[Quarantine Orders + Reason Codes]
    G --> J[Valid Cancellations: 'C' Prefix]
    G --> K[Accepted Sales Orders]
    H & I & J & K --> L[(DuckDB Warehouse + Reconciliation Manifest)]
    L --> M[Audit Evidence Report: Markdown + SHA-256]
    L --> N[Streamlit Lineage & Analytics Dashboard]