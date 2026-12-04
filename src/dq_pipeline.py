import json
from datetime import datetime, timezone
import duckdb
import pandas as pd

DB_PATH = "data/warehouse/retail_dq.duckdb"
RAW_CSV = "data/raw/uci_retail_v1.csv"
MANIFEST_PATH = "data/raw/manifest.json"


def run_pipeline():
    # 1. Manifest load karo (Lineage & Checksum proof ke liye)
    with open(MANIFEST_PATH, "r") as f:
        manifest = json.load(f)

    con = duckdb.connect(DB_PATH)

    # 2. Raw Staging (all_varchar=True taaki koi silent coercion ya crash na ho)
    con.execute(f"""
        CREATE OR REPLACE TABLE raw_staging AS
        SELECT
            ROW_NUMBER() OVER () AS raw_row_id,
            *
        FROM read_csv('{RAW_CSV}', all_varchar=True, header=True);
    """)

    df_raw = con.execute("SELECT * FROM raw_staging").df()

    # Exact duplicate flag (excluding raw_row_id)
    data_cols = [c for c in df_raw.columns if c != "raw_row_id"]
    is_dup = df_raw.duplicated(subset=data_cols, keep="first")

    accepted, canceled, duplicates, quarantined = [], [], [], []

    # 3. Deterministic Rule & Type Validation Engine (Mutually Exclusive)
    for idx, row in df_raw.iterrows():
        rec = row.to_dict()
        rec["source_sha256"] = manifest["sha256_checksum"]

        # Priority 1: Duplicate Check
        if is_dup.iloc[idx]:
            rec["outcome"] = "DUPLICATE"
            rec["reason_code"] = "EXACT_DUPLICATE_ROW"
            duplicates.append(rec)
            continue

        # Priority 2: Explicit Type & Completeness Checks (No silent coercion)
        reasons = []
        inv_no = str(rec["InvoiceNo"]).strip() if pd.notna(rec["InvoiceNo"]) else ""
        cust_id = str(rec["CustomerID"]).strip() if pd.notna(rec["CustomerID"]) else ""

        if not inv_no:
            reasons.append("MISSING_INVOICE_NO")
        if not cust_id or cust_id.lower() == "nan":
            reasons.append("MISSING_CUSTOMER_ID")

        # Safe numeric & timestamp parsing
        qty_val, price_val, date_val = None, None, None
        try:
            qty_val = int(float(rec["Quantity"]))
        except (ValueError, TypeError):
            reasons.append("INVALID_QUANTITY_TYPE")

        try:
            price_val = float(rec["UnitPrice"])
            if price_val <= 0:
                reasons.append("NON_POSITIVE_UNIT_PRICE")
        except (ValueError, TypeError):
            reasons.append("INVALID_PRICE_TYPE")

        try:
            date_val = pd.to_datetime(rec["InvoiceDate"], format="%Y-%m-%d %H:%M:%S", errors="raise")
        except Exception:
            reasons.append("INVALID_INVOICE_DATE")

        # Business Semantic Check: 'C' prefix = Cancellation vs Malformed Negative Qty
        is_cancel_code = inv_no.upper().startswith("C")
        if qty_val is not None:
            if is_cancel_code and qty_val >= 0:
                reasons.append("CANCELLATION_WITH_POSITIVE_QTY")
            elif not is_cancel_code and qty_val <= 0:
                reasons.append("NEGATIVE_OR_ZERO_QTY_WITHOUT_CANCEL_CODE")

        # Route to Quarantined if ANY check failed
        if reasons:
            rec["outcome"] = "QUARANTINED"
            rec["reason_code"] = " | ".join(reasons)
            quarantined.append(rec)
            continue

        # Typed fields attach karo clean records ke liye
        rec["Quantity_Typed"] = qty_val
        rec["UnitPrice_Typed"] = round(price_val, 2)
        rec["LineTotal_GBP"] = round(qty_val * price_val, 2)
        rec["InvoiceDate_Typed"] = date_val.strftime("%Y-%m-%d %H:%M:%S")

        # Priority 3: Valid Business Cancellation vs Accepted Sale
        if is_cancel_code:
            rec["outcome"] = "CANCELED"
            rec["reason_code"] = "VALID_UCI_CANCELLATION"
            canceled.append(rec)
        else:
            rec["outcome"] = "ACCEPTED"
            rec["reason_code"] = "VALID_SALE"
            accepted.append(rec)

    # 4. DuckDB Tables mein Idempotently Save Karo
    tables = {
        "accepted_orders": pd.DataFrame(accepted),
        "canceled_orders": pd.DataFrame(canceled),
        "duplicate_orders": pd.DataFrame(duplicates),
        "quarantine_orders": pd.DataFrame(quarantined),
    }

    for tbl_name, df_tbl in tables.items():
        con.register("temp_df", df_tbl)
        con.execute(f"CREATE OR REPLACE TABLE {tbl_name} AS SELECT * FROM temp_df;")

    # 5. Reconciliation Summary Table (Denominator Proof!)
    total_in = len(df_raw)
    total_out = len(accepted) + len(canceled) + len(duplicates) + len(quarantined)
    assert total_in == total_out, f"Reconciliation Mismatch! {total_in} != {total_out}"

    gross_sales = round(sum(r["LineTotal_GBP"] for r in accepted), 2)
    cancel_value = round(sum(r["LineTotal_GBP"] for r in canceled), 2)
    net_revenue = round(gross_sales + cancel_value, 2)

    recon_summary = pd.DataFrame([{
        "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": RAW_CSV,
        "source_sha256": manifest["sha256_checksum"],
        "total_input_rows": total_in,
        "accepted_rows": len(accepted),
        "canceled_rows": len(canceled),
        "duplicate_rows": len(duplicates),
        "quarantined_rows": len(quarantined),
        "total_accounted_rows": total_out,
        "reconciled_match": (total_in == total_out),
        "gross_sales_gbp": gross_sales,
        "cancellations_gbp": cancel_value,
        "net_revenue_gbp": net_revenue,
    }])

    con.register("temp_recon", recon_summary)
    con.execute("CREATE OR REPLACE TABLE reconciliation_manifest AS SELECT * FROM temp_recon;")
    con.close()

    print("=== DUCKDB RECONCILIATION SUMMARY ===")
    print(recon_summary.T.to_string(header=False))


if __name__ == "__main__":
    run_pipeline()