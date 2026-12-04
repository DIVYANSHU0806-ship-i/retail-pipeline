import hashlib
import os
import re
from datetime import datetime, timezone
import duckdb

AUTH_DB_PATH = "data/warehouse/auth_registry.duckdb"


def _hash_pw(password: str, salt: str = "retail_dq_p16_v2") -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()


def init_auth_db():
    os.makedirs("data/warehouse", exist_ok=True)
    con = duckdb.connect(AUTH_DB_PATH)
    con.execute("""
        CREATE TABLE IF NOT EXISTS app_users (
            username VARCHAR PRIMARY KEY,
            email VARCHAR,
            full_name VARCHAR,
            role VARCHAR,
            password_hash VARCHAR,
            created_at_utc VARCHAR,
            last_login_utc VARCHAR
        );
    """)
    cnt = con.execute("SELECT COUNT(*) FROM app_users").fetchone()[0]
    if cnt == 0:
        now = datetime.now(timezone.utc).isoformat()
        con.execute(
            "INSERT INTO app_users VALUES (?, ?, ?, ?, ?, ?, ?), (?, ?, ?, ?, ?, ?, ?)",
            [
                "divyanshu", "divyanshu@retaildq.io", "Divyanshu Singh (Lead DE)", "Data Engineer", _hash_pw("Admin@123"), now, now,
                "auditor", "audit@retaildq.io", "Compliance Reviewer", "Compliance Auditor", _hash_pw("Audit@123"), now, now,
            ],
        )
    con.close()


def check_password_strength(pw: str) -> tuple[int, str]:
    score = 0
    if len(pw) >= 8:
        score += 1
    if re.search(r"[A-Z]", pw) and re.search(r"[a-z]", pw):
        score += 1
    if re.search(r"\d", pw):
        score += 1
    if re.search(r"[^A-Za-z0-9]", pw):
        score += 1
    labels = {0: "Very Weak", 1: "Weak", 2: "Fair", 3: "Strong", 4: "Enterprise Strong"}
    return score, labels[score]


def register_user(username: str, email: str, full_name: str, role: str, password: str) -> tuple[bool, str]:
    username = username.strip().lower()
    email = email.strip().lower()
    if not re.match(r"^[a-z0-9_]{3,20}$", username):
        return False, "Username must be 3–20 lowercase letters, numbers, or underscores."
    if "@" not in email or "." not in email:
        return False, "Please enter a valid email address."
    score, _ = check_password_strength(password)
    if score < 2:
        return False, "Password too weak! Use at least 8 chars with letters and numbers."

    init_auth_db()
    con = duckdb.connect(AUTH_DB_PATH)
    exists = con.execute("SELECT 1 FROM app_users WHERE username = ?", [username]).fetchone()
    if exists:
        con.close()
        return False, f"Username '@{username}' is already taken."
    now = datetime.now(timezone.utc).isoformat()
    con.execute(
        "INSERT INTO app_users VALUES (?, ?, ?, ?, ?, ?, ?)",
        [username, email, full_name.strip() or username, role, _hash_pw(password), now, now],
    )
    con.close()
    return True, "Account provisioned with PBKDF2-SHA256 encryption! Switch to Login tab."


def authenticate_user(username: str, password: str) -> dict | None:
    init_auth_db()
    con = duckdb.connect(AUTH_DB_PATH)
    row = con.execute(
        "SELECT username, email, full_name, role, password_hash FROM app_users WHERE username = ? OR email = ?",
        [username.strip().lower(), username.strip().lower()],
    ).fetchone()
    if row and row[4] == _hash_pw(password):
        now = datetime.now(timezone.utc).isoformat()
        con.execute("UPDATE app_users SET last_login_utc = ? WHERE username = ?", [now, row[0]])
        con.close()
        return {
            "username": row[0],
            "email": row[1],
            "full_name": row[2],
            "role": row[3],
            "session_id": hashlib.sha256(f"{row[0]}:{now}".encode()).hexdigest()[:12].upper(),
            "login_time": now[:19].replace("T", " ") + " UTC",
        }
    con.close()
    return None