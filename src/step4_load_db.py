import sqlite3
import pandas as pd

# 1. SQLite database se connect karo (nahi hai toh khud ban jayega)
conn = sqlite3.connect("data/retail_audit.db")

# 2. Teeno CSV files padho
df_clean = pd.read_csv("data/clean_orders.csv")
df_quarantine = pd.read_csv("data/quarantine_orders.csv")
df_recon = pd.read_csv("data/reconciliation_report.csv")

# 3. SQLite tables mein save karo
df_clean.to_sql("clean_orders", conn, if_exists="replace", index=False)
df_quarantine.to_sql("quarantine_orders", conn, if_exists="replace", index=False)
df_recon.to_sql("reconciliation_report", conn, if_exists="replace", index=False)

# 4. Ek SQL Query chalakar check karo!
query = """
SELECT recon_status, COUNT(*) as total_orders, SUM(difference) as net_difference
FROM reconciliation_report
GROUP BY recon_status
"""
summary = pd.read_sql_query(query, conn)

print("=== SQL DATABASE AUDIT SUMMARY ===")
print(summary.to_string(index=False))

conn.close()