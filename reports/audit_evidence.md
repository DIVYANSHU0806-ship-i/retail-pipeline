# Retail Data Quality & Reconciliation Audit Evidence

## 1. Global Denominator Reconciliation (Post-Ingestion & Repair)
- **Total Raw Input Rows Across Batches:** `3000`
- **Accepted Sales (incl. 34 repaired):** `2784`
- **Valid Cancellations (`C`):** `100`
- **Duplicate Rows Isolated:** `65`
- **Unrecoverable Quarantined Rows:** `51`
- **Exact Reconciliation Check:** `3000 == 3000` (`True`)

## 2. Batch Lineage & SHA-256 Manifest

| batch_id                | contract_version   |   total_input_rows |   accepted_rows |   canceled_rows |   duplicate_rows |   quarantined_rows |   net_revenue_gbp | source_sha256                                                    |
|:------------------------|:-------------------|-------------------:|----------------:|----------------:|-----------------:|-------------------:|------------------:|:-----------------------------------------------------------------|
| batch_01_v1_v1_f8b6d112 | v1                 |               2000 |            1850 |              60 |               40 |                 50 |           88467.3 | f8b6d112a58c5fcfa7927e44a0db515341e08a0b43d64460dd09d0184535d4c5 |
| batch_02_v2_v2_a5bdf9ba | v2                 |               1000 |             900 |              40 |               25 |                 35 |           41254.6 | a5bdf9ba04e5c1bf88ee0348fcc8b12a12ab8db9ef08633765386341713137e0 |

## 3. Column Missing-Value Profile

| batch_id                | column_name   |   missing_count |   total_rows |   missing_pct |
|:------------------------|:--------------|----------------:|-------------:|--------------:|
| batch_01_v1_v1_f8b6d112 | InvoiceNo     |               0 |         2000 |           0   |
| batch_01_v1_v1_f8b6d112 | StockCode     |               0 |         2000 |           0   |
| batch_01_v1_v1_f8b6d112 | Description   |               0 |         2000 |           0   |
| batch_01_v1_v1_f8b6d112 | Quantity      |               0 |         2000 |           0   |
| batch_01_v1_v1_f8b6d112 | InvoiceDate   |               0 |         2000 |           0   |
| batch_01_v1_v1_f8b6d112 | UnitPrice     |               0 |         2000 |           0   |
| batch_01_v1_v1_f8b6d112 | CustomerID    |              10 |         2000 |           0.5 |
| batch_01_v1_v1_f8b6d112 | Country       |               0 |         2000 |           0   |
| batch_02_v2_v2_a5bdf9ba | InvoiceNo     |               0 |         1000 |           0   |
| batch_02_v2_v2_a5bdf9ba | StockCode     |               0 |         1000 |           0   |
| batch_02_v2_v2_a5bdf9ba | Description   |               0 |         1000 |           0   |
| batch_02_v2_v2_a5bdf9ba | Quantity      |               0 |         1000 |           0   |
| batch_02_v2_v2_a5bdf9ba | InvoiceDate   |               0 |         1000 |           0   |
| batch_02_v2_v2_a5bdf9ba | UnitPrice     |               0 |         1000 |           0   |
| batch_02_v2_v2_a5bdf9ba | CustomerID    |               7 |         1000 |           0.7 |
| batch_02_v2_v2_a5bdf9ba | Country       |               0 |         1000 |           0   |
