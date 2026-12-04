import pandas as pd

# 1. Raw orders file read karo
df = pd.read_csv("data/raw_orders.csv")

clean_rows = []
quarantine_rows = []

# Duplicate check karne ke liye pehle duplicate flag bana lo
is_duplicate = df.duplicated(keep="first")

# 2. Ek-ek row ko check karo (Rules Engine)
for index, row in df.iterrows():
    reasons = []

    # Rule 1: Duplicate check
    if is_duplicate[index]:
        reasons.append("DUPLICATE_RECORD")

    # Rule 2: Missing customer_id check
    if pd.isna(row["customer_id"]) or str(row["customer_id"]).strip() == "":
        reasons.append("MISSING_CUSTOMER_ID")

    # Rule 3: Invalid amount check (0 ya minus)
    if row["amount"] <= 0:
        reasons.append("INVALID_AMOUNT")

    # Decision: Agar koi bhi galti mili toh Quarantine, warna Clean!
    if len(reasons) > 0:
        bad_row = row.to_dict()
        bad_row["failure_reason"] = " | ".join(reasons)
        quarantine_rows.append(bad_row)
    else:
        clean_rows.append(row.to_dict())

# 3. Alag-alag CSV files mein save karo
df_clean = pd.DataFrame(clean_rows)
df_quarantine = pd.DataFrame(quarantine_rows)

df_clean.to_csv("data/clean_orders.csv", index=False)
df_quarantine.to_csv("data/quarantine_orders.csv", index=False)

print(f"Total Raw Orders: {len(df)}")
print(f"Clean Orders (Saved): {len(df_clean)}")
print(f"Quarantine Orders (Rejected): {len(df_quarantine)}")