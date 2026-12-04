import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
import pandas as pd

def generate_dataset():
    random.seed(42)  # Fixed seed taaki har baar exact same data bane (Deterministic)
    
    products = [
        ("85123A", "WHITE HANGING HEART T-LIGHT HOLDER", 2.55),
        ("71053", "WHITE METAL LANTERN", 3.39),
        ("84406B", "CREAM CUPID HEARTS COAT HANGER", 2.75),
        ("22752", "SET 7 BABUSHKA NESTING BOXES", 7.65),
        ("21730", "GLASS STAR FROSTED T-LIGHT HOLDER", 4.25),
    ]
    countries = ["United Kingdom", "France", "Germany", "EIRE", "Netherlands"]
    base_time = datetime(2026, 11, 1, 9, 0, 0)
    
    rows = []
    # 1. 1,850 Valid Sales Orders banao
    for i in range(1, 1851):
        stock_code, desc, price = random.choice(products)
        rows.append({
            "InvoiceNo": str(536365 + i),
            "StockCode": stock_code,
            "Description": desc,
            "Quantity": str(random.randint(1, 24)),
            "InvoiceDate": (base_time + timedelta(minutes=i * 5)).strftime("%Y-%m-%d %H:%M:%S"),
            "UnitPrice": str(price),
            "CustomerID": str(random.randint(13000, 18000)),
            "Country": random.choice(countries),
        })

    # 2. 60 Valid Business Cancellations ('C' prefix + Negative Quantity — UCI Semantics!)
    for i in range(1, 61):
        stock_code, desc, price = random.choice(products)
        rows.append({
            "InvoiceNo": f"C{539000 + i}",
            "StockCode": stock_code,
            "Description": desc,
            "Quantity": str(-random.randint(1, 5)),  # Valid return!
            "InvoiceDate": (base_time + timedelta(days=5, minutes=i * 10)).strftime("%Y-%m-%d %H:%M:%S"),
            "UnitPrice": str(price),
            "CustomerID": str(random.randint(13000, 18000)),
            "Country": "United Kingdom",
        })

    # 3. 50 Malformed / Bad Rows (Quarantine mein jaani chahiye!)
    for i in range(1, 51):
        stock_code, desc, price = random.choice(products)
        defect_type = i % 4
        inv_no = str(540000 + i)
        qty = str(random.randint(1, 10))
        inv_date = (base_time + timedelta(days=7, minutes=i)).strftime("%Y-%m-%d %H:%M:%S")
        u_price = str(price)
        cust_id = str(random.randint(13000, 18000))

        if defect_type == 0:
            cust_id = ""  # Missing CustomerID
        elif defect_type == 1:
            u_price = "-4.50"  # Invalid negative price
        elif defect_type == 2:
            qty = "-3"  # Negative quantity WITHOUT 'C' cancellation invoice!
        elif defect_type == 3:
            inv_date = "INVALID_DATE_2026"  # Corrupt date string (Type coercion trap!)

        rows.append({
            "InvoiceNo": inv_no,
            "StockCode": stock_code,
            "Description": desc,
            "Quantity": qty,
            "InvoiceDate": inv_date,
            "UnitPrice": u_price,
            "CustomerID": cust_id,
            "Country": "United Kingdom",
        })

    # 4. 40 Exact Duplicate Rows add karo
    duplicates = random.sample(rows[:1850], 40)
    rows.extend(duplicates)

    # Shuffle rows taaki sab mixed rahe
    random.shuffle(rows)
    df = pd.DataFrame(rows)
    
    raw_path = "data/raw/uci_retail_v1.csv"
    df.to_csv(raw_path, index=False)

    # SHA-256 Checksum calculate karo (Provenance Proof!)
    with open(raw_path, "rb") as f:
        file_hash = hashlib.sha256(f.read()).hexdigest()

    manifest = {
        "dataset_name": "UCI Online Retail Semantic Fixture v1",
        "source_reference": "https://archive.ics.uci.edu/dataset/352/online+retail (Synthetic Semantic Replica)",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "file_path": raw_path,
        "sha256_checksum": file_hash,
        "total_generated_rows": len(df),
        "currency": "GBP (£)"
    }

    with open("data/raw/manifest.json", "w") as f:
        json.dump(manifest, f, indent=4)

    print(f"✅ Dataset generated: {len(df)} rows saved to {raw_path}")
    print(f"🔐 SHA-256 Checksum: {file_hash}")

if __name__ == "__main__":
    generate_dataset()