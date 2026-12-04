import pandas as pd

# 1. Clean orders aur Payments load karo
orders = pd.read_csv("data/clean_orders.csv")
payments = pd.read_csv("data/raw_payments.csv")

# 2. Dono tables ko 'order_id' par outer join karo taaki koi record chhute nahi
merged = pd.merge(
    orders,
    payments,
    on="order_id",
    how="outer",
    indicator=True
)

# Missing amounts ko 0 maan lo taaki minus/difference nikal sakein
merged["amount"] = merged["amount"].fillna(0)
merged["paid_amount"] = merged["paid_amount"].fillna(0)
merged["difference"] = merged["amount"] - merged["paid_amount"]

# 3. Har row ko Reconciliation Status assign karo
def get_status(row):
    if row["_merge"] == "left_only":
        return "MISSING_PAYMENT"
    elif row["_merge"] == "right_only":
        return "ORPHAN_PAYMENT"
    elif row["difference"] != 0:
        return "AMOUNT_MISMATCH"
    else:
        return "MATCHED"

merged["recon_status"] = merged.apply(get_status, axis=1)

# Clean columns select karke report save karo
report = merged[[
    "order_id", "customer_id", "payment_id",
    "amount", "paid_amount", "difference", "recon_status"
]]

report.to_csv("data/reconciliation_report.csv", index=False)

print("=== RECONCILIATION AUDIT REPORT ===")
print(report.to_string(index=False))