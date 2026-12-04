import duckdb
import pandas as pd
import pytest
from src.pipeline import DB_PATH, ingest_batch, reset_warehouse, run_quarantine_repair


def setup_clean_batches():
    reset_warehouse()
    ingest_batch("data/raw/batch_01_v1.csv", contract_version="v1")
    ingest_batch("data/raw/batch_02_v2.csv", contract_version="v2")


def test_1_idempotent_sha256_skip():
    """Re-ingesting the exact same batch file does not duplicate rows."""
    setup_clean_batches()
    ingest_batch("data/raw/batch_01_v1.csv", contract_version="v1")
    con = duckdb.connect(DB_PATH, read_only=True)
    total_in = con.execute("SELECT SUM(total_input_rows) FROM run_ledger").fetchone()[0]
    con.close()
    assert total_in == 3000


def test_2_uci_cancellation_vs_malformed_boundary():
    """'C' prefix with negative qty -> canceled; malformed 'C' or negative qty without 'C' -> quarantined."""
    con = duckdb.connect(DB_PATH, read_only=True)
    cancel_reasons = con.execute("SELECT DISTINCT reason_code FROM canceled_orders").fetchall()
    bad_c = con.execute("SELECT COUNT(*) FROM quarantine_orders WHERE reason_code LIKE '%CANCELLATION_WITH_POSITIVE_QTY%'").fetchone()[0]
    bad_neg = con.execute("SELECT COUNT(*) FROM quarantine_orders WHERE reason_code LIKE '%NEGATIVE_OR_ZERO_QTY_WITHOUT_CANCEL_CODE%'").fetchone()[0]
    zero_price = con.execute("SELECT COUNT(*) FROM quarantine_orders WHERE reason_code LIKE '%NON_POSITIVE_UNIT_PRICE%'").fetchone()[0]
    con.close()

    assert cancel_reasons == [("VALID_UCI_CANCELLATION",)]
    assert bad_c > 0 and bad_neg > 0 and zero_price > 0


def test_3_schema_contract_enforcement(tmp_path):
    """v1 rejects unexpected optional column 'SalesChannel', while v2 accepts it."""
    with pytest.raises(ValueError, match="Unexpected fields"):
        ingest_batch("data/raw/batch_02_v2.csv", contract_version="v1")

    bad_csv = tmp_path / "missing_col.csv"
    pd.DataFrame({"InvoiceNo": ["123"]}).to_csv(bad_csv, index=False)
    with pytest.raises(ValueError, match="Missing required fields"):
        ingest_batch(str(bad_csv), contract_version="v1")


def test_4_quarantine_repair_and_global_reconciliation():
    """Repairing recoverable rows updates accepted_orders and preserves exact 3,000 denominator."""
    setup_clean_batches()
    run_quarantine_repair()

    con = duckdb.connect(DB_PATH, read_only=True)
    acc = con.execute("SELECT COUNT(*) FROM accepted_orders").fetchone()[0]
    can = con.execute("SELECT COUNT(*) FROM canceled_orders").fetchone()[0]
    dup = con.execute("SELECT COUNT(*) FROM duplicate_orders").fetchone()[0]
    qua = con.execute("SELECT COUNT(*) FROM quarantine_orders").fetchone()[0]
    rep = con.execute("SELECT COUNT(*) FROM repair_audit_log").fetchone()[0]
    con.close()

    assert rep == 34
    assert (acc + can + dup + qua) == 3000