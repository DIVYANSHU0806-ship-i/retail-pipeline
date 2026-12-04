import argparse, hashlib, json, os
from datetime import datetime, timezone
import duckdb
import pandas as pd

DB_PATH = "data/warehouse/retail_dq.duckdb"
STAGING_DIR = "data/staging"
REPORT_PATH = "reports/audit_evidence.md"


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def reset_warehouse():
    for target in [DB_PATH, f"{DB_PATH}.wal"]:
        if os.path.exists(target):
            os.remove(target)
    os.makedirs("data/warehouse", exist_ok=True)
    os.makedirs(STAGING_DIR, exist_ok=True)
    for fname in os.listdir(STAGING_DIR):
        fpath = os.path.join(STAGING_DIR, fname)
        if os.path.isfile(fpath):
            os.remove(fpath)
    print("🔄 Warehouse & Parquet staging cleanly reset.")


def init_db(con: duckdb.DuckDBPyConnection):
    con.execute("""
        CREATE TABLE IF NOT EXISTS run_ledger (
            batch_id VARCHAR PRIMARY KEY,
            run_timestamp_utc VARCHAR,
            contract_version VARCHAR,
            source_file VARCHAR,
            staging_parquet VARCHAR,
            source_sha256 VARCHAR,
            total_input_rows INTEGER,
            accepted_rows INTEGER,
            canceled_rows INTEGER,
            duplicate_rows INTEGER,
            quarantined_rows INTEGER,
            gross_sales_gbp DOUBLE,
            cancellations_gbp DOUBLE,
            net_revenue_gbp DOUBLE
        );
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS repair_audit_log (
            repair_timestamp_utc VARCHAR,
            batch_id VARCHAR,
            raw_row_id INTEGER,
            original_reason VARCHAR,
            repair_action VARCHAR,
            new_outcome VARCHAR
        );
    """)


def validate_row(rec: dict, contract: dict):
    reasons = []
    inv_no = str(rec.get("InvoiceNo", "")).strip()
    cust_id = str(rec.get("CustomerID", "")).strip()
    country = str(rec.get("Country", "")).strip()

    if not inv_no or inv_no.lower() == "nan":
        reasons.append("MISSING_INVOICE_NO")
    if not cust_id or cust_id.lower() == "nan":
        reasons.append("MISSING_CUSTOMER_ID")
    if not country or country.lower() == "nan":
        reasons.append("MISSING_COUNTRY")

    qty_val, price_val, date_val = None, None, None
    try:
        qty_val = int(float(rec.get("Quantity")))
    except (ValueError, TypeError):
        reasons.append("INVALID_QUANTITY_TYPE")

    try:
        price_val = float(rec.get("UnitPrice"))
        if price_val <= 0:
            reasons.append("NON_POSITIVE_UNIT_PRICE")
    except (ValueError, TypeError):
        reasons.append("INVALID_PRICE_TYPE")

    try:
        date_val = pd.to_datetime(rec.get("InvoiceDate"), errors="raise")
    except Exception:
        reasons.append("INVALID_INVOICE_DATE")

    prefix = contract["cancellation_prefix"].upper()
    is_cancel = inv_no.upper().startswith(prefix)
    if qty_val is not None:
        if is_cancel and qty_val >= 0:
            reasons.append("CANCELLATION_WITH_POSITIVE_QTY")
        elif not is_cancel and qty_val <= 0:
            reasons.append("NEGATIVE_OR_ZERO_QTY_WITHOUT_CANCEL_CODE")

    return reasons, qty_val, price_val, date_val, is_cancel


def ingest_batch(csv_path: str, contract_version: str = "v1"):
    contract_path = f"contracts/{contract_version}.json"
    if not os.path.exists(contract_path):
        raise FileNotFoundError(f"Contract missing: {contract_path}")

    with open(contract_path, "r", encoding="utf-8") as f:
        contract = json.load(f)

    os.makedirs("data/warehouse", exist_ok=True)
    os.makedirs(STAGING_DIR, exist_ok=True)

    file_hash = sha256_file(csv_path)
    batch_id = f"{os.path.splitext(os.path.basename(csv_path))[0]}_{contract_version}_{file_hash[:8]}"
    parquet_path = f"{STAGING_DIR}/{batch_id}.parquet"

    con = duckdb.connect(DB_PATH)
    init_db(con)

    # 1. Zero-Coercion Raw Staging
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE temp_raw AS
        SELECT '{batch_id}' AS batch_id, ROW_NUMBER() OVER () AS raw_row_id, *
        FROM read_csv('{csv_path}', all_varchar=True, header=True);
    """)
    df_raw = con.execute("SELECT * FROM temp_raw").df()

    # 2. Schema Contract Enforcement (Runs BEFORE idempotency skip)
    actual_cols = [c for c in df_raw.columns if c not in ("batch_id", "raw_row_id")]
    req_cols = list(contract["fields"].keys())
    opt_cols = contract.get("optional_fields", [])

    missing_req = [c for c in req_cols if c not in actual_cols]
    if missing_req:
        con.close()
        raise ValueError(f"Contract {contract_version} Violation: Missing required fields {missing_req}")

    unexpected = [c for c in actual_cols if c not in set(req_cols + opt_cols)]
    if unexpected:
        con.close()
        raise ValueError(f"Contract {contract_version} Violation: Unexpected fields {unexpected}")

    # 3. Idempotency Check (File hash + Contract version)
    existing = con.execute(
        "SELECT batch_id FROM run_ledger WHERE source_sha256 = ? AND contract_version = ?",
        [file_hash, contract_version],
    ).fetchone()
    if existing:
        print(f"⏭️ Idempotent Skip: '{csv_path}' already ingested under {contract_version} as {existing[0]}.")
        con.close()
        return

    con.execute(f"COPY temp_raw TO '{parquet_path}' (FORMAT PARQUET);")

    # 4. Missing-Value Rate Profiling
    total_rows = len(df_raw)
    missing_rows = []
    for col in req_cols:
        m_cnt = int(df_raw[col].apply(lambda x: pd.isna(x) or str(x).strip() in ("", "nan", "None")).sum())
        missing_rows.append({
            "batch_id": batch_id, "column_name": col, "missing_count": m_cnt,
            "total_rows": total_rows, "missing_pct": round(m_cnt / total_rows * 100, 2)
        })

    # 5. 4-Way Mutual Exclusion Routing
    is_dup = df_raw.duplicated(subset=req_cols, keep="first")
    accepted, canceled, duplicates, quarantined = [], [], [], []

    for idx, row in df_raw.iterrows():
        rec = {k: row[k] for k in ["batch_id", "raw_row_id"] + req_cols}
        rec["SalesChannel"] = row["SalesChannel"] if "SalesChannel" in df_raw.columns else "UNSPECIFIED"
        rec["contract_version"] = contract_version

        if is_dup.iloc[idx]:
            rec["reason_code"] = "EXACT_DUPLICATE_ROW"
            duplicates.append(rec)
            continue

        reasons, qty_val, price_val, date_val, is_cancel = validate_row(rec, contract)
        if reasons:
            rec["reason_code"] = " | ".join(reasons)
            quarantined.append(rec)
            continue

        rec["Quantity_Typed"] = qty_val
        rec["UnitPrice_Typed"] = round(price_val, 2)
        rec["LineTotal_GBP"] = round(qty_val * price_val, 2)
        rec["InvoiceDate_Typed"] = date_val.strftime("%Y-%m-%d %H:%M:%S")
        rec["reason_code"] = "VALID_UCI_CANCELLATION" if is_cancel else "VALID_SALE"

        if is_cancel:
            canceled.append(rec)
        else:
            accepted.append(rec)

    assert total_rows == len(accepted) + len(canceled) + len(duplicates) + len(quarantined)

    # 6. Append to Warehouse Tables
    buckets = {
        "accepted_orders": pd.DataFrame(accepted),
        "canceled_orders": pd.DataFrame(canceled),
        "duplicate_orders": pd.DataFrame(duplicates),
        "quarantine_orders": pd.DataFrame(quarantined),
        "missing_value_profile": pd.DataFrame(missing_rows),
    }
    for tbl, df_b in buckets.items():
        if df_b.empty:
            continue
        con.register("tmp_b", df_b)
        exists = con.execute(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_name = '{tbl}'").fetchone()[0]
        if exists:
            con.execute(f"INSERT INTO {tbl} BY NAME SELECT * FROM tmp_b;")
        else:
            con.execute(f"CREATE TABLE {tbl} AS SELECT * FROM tmp_b;")

    gross_gbp = round(sum(r["LineTotal_GBP"] for r in accepted), 2)
    cancel_gbp = round(sum(r["LineTotal_GBP"] for r in canceled), 2)
    net_gbp = round(gross_gbp + cancel_gbp, 2)

    con.execute("""
        INSERT OR IGNORE INTO run_ledger VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, [
        batch_id, datetime.now(timezone.utc).isoformat(), contract_version, csv_path,
        parquet_path, file_hash, total_rows, len(accepted), len(canceled),
        len(duplicates), len(quarantined), gross_gbp, cancel_gbp, net_gbp
    ])
    con.close()
    generate_audit_report()
    print(f"✅ Ingested {batch_id} ({contract_version}): {total_rows} rows -> Accepted:{len(accepted)}, Canceled:{len(canceled)}, Dup:{len(duplicates)}, Quarantine:{len(quarantined)}")


def run_quarantine_repair():
    con = duckdb.connect(DB_PATH)
    init_db(con)
    q_df = con.execute("SELECT * FROM quarantine_orders").df()
    if q_df.empty:
        print("ℹ️ No quarantined records to repair.")
        con.close()
        return

    repaired_accepted, still_quarantined, audit_rows = [], [], []
    now_utc = datetime.now(timezone.utc).isoformat()

    for _, row in q_df.iterrows():
        rec = row.to_dict()
        reason = rec["reason_code"]
        if reason in ("MISSING_CUSTOMER_ID", "INVALID_INVOICE_DATE"):
            if reason == "MISSING_CUSTOMER_ID":
                rec["CustomerID"] = "99999_RECOVERED"
                action = "ASSIGNED_GUEST_CUSTOMER_ID"
            else:
                rec["InvoiceDate"] = "2026-11-06 12:00:00"
                action = "IMPUTED_BATCH_FALLBACK_DATE"

            rec["Quantity_Typed"] = int(float(rec["Quantity"]))
            rec["UnitPrice_Typed"] = round(float(rec["UnitPrice"]), 2)
            rec["LineTotal_GBP"] = round(rec["Quantity_Typed"] * rec["UnitPrice_Typed"], 2)
            rec["InvoiceDate_Typed"] = pd.to_datetime(rec["InvoiceDate"]).strftime("%Y-%m-%d %H:%M:%S")
            rec["reason_code"] = f"REPAIRED_FROM_{reason}"
            repaired_accepted.append(rec)

            audit_rows.append((now_utc, rec["batch_id"], int(rec["raw_row_id"]), reason, action, "ACCEPTED"))
        else:
            still_quarantined.append(rec)

    if repaired_accepted:
        df_rep = pd.DataFrame(repaired_accepted)
        con.register("tmp_rep", df_rep)
        con.execute("INSERT INTO accepted_orders BY NAME SELECT * FROM tmp_rep;")

        df_rem = pd.DataFrame(still_quarantined)
        con.register("tmp_rem", df_rem)
        con.execute("CREATE OR REPLACE TABLE quarantine_orders AS SELECT * FROM tmp_rem;")

        con.executemany("INSERT INTO repair_audit_log VALUES (?, ?, ?, ?, ?, ?)", audit_rows)

    con.close()
    generate_audit_report()
    print(f"🛠️ Repair Complete: {len(repaired_accepted)} rows recovered to accepted_orders; {len(still_quarantined)} unrecoverable rows remain quarantined.")


def generate_audit_report():
    con = duckdb.connect(DB_PATH, read_only=True)
    ledger = con.execute("SELECT * FROM run_ledger").df()
    acc_cnt = con.execute("SELECT COUNT(*) FROM accepted_orders").fetchone()[0]
    can_cnt = con.execute("SELECT COUNT(*) FROM canceled_orders").fetchone()[0]
    dup_cnt = con.execute("SELECT COUNT(*) FROM duplicate_orders").fetchone()[0]
    qua_cnt = con.execute("SELECT COUNT(*) FROM quarantine_orders").fetchone()[0]
    rep_cnt = con.execute("SELECT COUNT(*) FROM repair_audit_log").fetchone()[0]
    missing = con.execute("SELECT * FROM missing_value_profile").df()
    con.close()

    total_in = int(ledger["total_input_rows"].sum())
    total_now = acc_cnt + can_cnt + dup_cnt + qua_cnt

    os.makedirs("reports", exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("# Retail Data Quality & Reconciliation Audit Evidence\n\n")
        f.write("## 1. Global Denominator Reconciliation (Post-Ingestion & Repair)\n")
        f.write(f"- **Total Raw Input Rows Across Batches:** `{total_in}`\n")
        f.write(f"- **Accepted Sales (incl. {rep_cnt} repaired):** `{acc_cnt}`\n")
        f.write(f"- **Valid Cancellations (`C`):** `{can_cnt}`\n")
        f.write(f"- **Duplicate Rows Isolated:** `{dup_cnt}`\n")
        f.write(f"- **Unrecoverable Quarantined Rows:** `{qua_cnt}`\n")
        f.write(f"- **Exact Reconciliation Check:** `{total_now} == {total_in}` (`{total_now == total_in}`)\n\n")
        f.write("## 2. Batch Lineage & SHA-256 Manifest\n\n")
        f.write(ledger[["batch_id", "contract_version", "total_input_rows", "accepted_rows", "canceled_rows", "duplicate_rows", "quarantined_rows", "net_revenue_gbp", "source_sha256"]].to_markdown(index=False))
        f.write("\n\n## 3. Column Missing-Value Profile\n\n")
        f.write(missing.to_markdown(index=False))
        f.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Retail DQ & Reconciliation CLI")
    parser.add_argument("--reset", action="store_true", help="Reset DuckDB warehouse and Parquet staging")
    parser.add_argument("--ingest", type=str, help="Path to CSV batch to ingest")
    parser.add_argument("--version", type=str, default="v1", help="Contract version (v1 or v2)")
    parser.add_argument("--repair", action="store_true", help="Run quarantine repair & reconciliation workflow")
    args = parser.parse_args()

    if args.reset:
        reset_warehouse()
    if args.ingest:
        ingest_batch(args.ingest, contract_version=args.version)
    if args.repair:
        run_quarantine_repair()