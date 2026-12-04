import pandas as pd

# 1. Orders Data
orders = pd.DataFrame({
    "order_id": ["ORD101", "ORD102", "ORD103", "ORD104", "ORD104", "ORD105"],
    "customer_id": ["CUST1", "CUST2", None, "CUST4", "CUST4", "CUST5"],
    "amount": [500, 1200, 800, -100, -100, 1500],
    "order_date": [
        "2026-12-01",
        "2026-12-01",
        "2026-12-02",
        "2026-12-02",
        "2026-12-02",
        "2026-12-03",
    ],
})

# 2. Payments Data
payments = pd.DataFrame({
    "payment_id": ["PAY01", "PAY02", "PAY03", "PAY04"],
    "order_id": ["ORD101", "ORD102", "ORD105", "ORD999"],
    "paid_amount": [500, 1000, 1500, 700],
})

# CSV files save karo
orders.to_csv("data/raw_orders.csv", index=False)
payments.to_csv("data/raw_payments.csv", index=False)

print("Done! Dono CSV files 'data' folder mein ban gayi hain.")