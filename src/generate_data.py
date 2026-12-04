import hashlib, json, os, random
from datetime import datetime, timedelta, timezone
import pandas as pd

def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

def make_batch(seed, n_valid, n_cancel, n_bad, n_dup, start_inv, add_channel=False):
    random.seed(seed)
    items = [("85123A", "T-LIGHT HOLDER", 2.55), ("71053", "METAL LANTERN", 3.39), ("22752", "NESTING BOXES", 7.65)]
    countries = ["United Kingdom", "France", "Germany", "EIRE"]
    t0 = datetime(2026, 11, 1, 9, 0, 0)
    rows = []

    for i in range(n_valid):
        code, desc, price = random.choice(items)
        rows.append({
            "InvoiceNo": str(start_inv + i), "StockCode": code, "Description": desc,
            "Quantity": str(random.randint(1, 20)), "InvoiceDate": (t0 + timedelta(minutes=i*4)).strftime("%Y-%m-%d %H:%M:%S"),
            "UnitPrice": str(price), "CustomerID": str(random.randint(13000, 18000)), "Country": random.choice(countries)
        })

    for i in range(n_cancel):
        code, desc, price = random.choice(items)
        rows.append({
            "InvoiceNo": f"C{start_inv + 5000 + i}", "StockCode": code, "Description": desc,
            "Quantity": str(-random.randint(1, 5)), "InvoiceDate": (t0 + timedelta(days=3, minutes=i*7)).strftime("%Y-%m-%d %H:%M:%S"),
            "UnitPrice": str(price), "CustomerID": str(random.randint(13000, 18000)), "Country": "United Kingdom"
        })

    for i in range(n_bad):
        code, desc, price = random.choice(items)
        r = {
            "InvoiceNo": str(start_inv + 9000 + i), "StockCode": code, "Description": desc,
            "Quantity": "5", "InvoiceDate": (t0 + timedelta(days=5, minutes=i)).strftime("%Y-%m-%d %H:%M:%S"),
            "UnitPrice": str(price), "CustomerID": str(random.randint(13000, 18000)), "Country": "United Kingdom"
        }
        kind = i % 5
        if kind == 0: r["CustomerID"] = ""
        elif kind == 1: r["UnitPrice"] = "0.0"
        elif kind == 2: r["Quantity"] = "-2"          # Negative without 'C'
        elif kind == 3: r["InvoiceDate"] = "BAD_DATE"
        elif kind == 4: r["InvoiceNo"] = f"C{start_inv + 9000 + i}"  # 'C' with positive qty!
        rows.append(r)

    rows.extend(random.sample(rows[:n_valid], n_dup))
    random.shuffle(rows)
    df = pd.DataFrame(rows)
    if add_channel:
        df["SalesChannel"] = [random.choice(["WEB", "MOBILE"]) for _ in range(len(df))]
    return df

if __name__ == "__main__":
    os.makedirs("data/raw", exist_ok=True)
    b1 = make_batch(42, 1850, 60, 50, 40, 536000, add_channel=False)   # 2,000 rows (v1)
    b2 = make_batch(99, 900, 40, 35, 25, 550000, add_channel=True)    # 1,000 rows (v2)

    p1, p2 = "data/raw/batch_01_v1.csv", "data/raw/batch_02_v2.csv"
    b1.to_csv(p1, index=False)
    b2.to_csv(p2, index=False)

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "batches": {
            "batch_01_v1": {"path": p1, "contract": "v1", "rows": len(b1), "sha256": sha256_file(p1)},
            "batch_02_v2": {"path": p2, "contract": "v2", "rows": len(b2), "sha256": sha256_file(p2)},
        }
    }
    with open("data/raw/manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print("✅ Generated batch_01_v1 (2000 rows) & batch_02_v2 (1000 rows) + manifest.json")