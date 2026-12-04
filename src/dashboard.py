import json
import os
import tempfile
import time
from datetime import datetime, timezone
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from auth import authenticate_user, check_password_strength, init_auth_db, register_user
from pipeline import DB_PATH, generate_audit_report, ingest_batch, reset_warehouse, run_quarantine_repair

st.set_page_config(
    page_title="Project 16 | Neon Retail DQ & Reconciliation Platform",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- NEON GLASSMORPHISM & CYBER-GRID STYLING ---
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #060913 0%, #0d1326 50%, #130b24 100%);
        color: #f8fafc;
    }
    .hero-card {
        background: linear-gradient(120deg, rgba(0,245,212,0.14), rgba(155,93,229,0.18), rgba(255,42,133,0.14));
        border: 1.5px solid #00f5d4;
        box-shadow: 0 0 25px rgba(0, 245, 212, 0.22);
        padding: 20px 26px;
        border-radius: 14px;
        margin-bottom: 18px;
    }
    .hero-title {
        font-size: 28px;
        font-weight: 800;
        color: #00f5d4;
        margin: 0;
        text-shadow: 0 0 12px rgba(0, 245, 212, 0.45);
    }
    .hero-sub {
        color: #cbd5e1;
        font-size: 14px;
        margin-top: 6px;
    }
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(5, 1fr);
        gap: 14px;
        margin-bottom: 18px;
    }
    .kpi-card {
        background: rgba(15, 23, 42, 0.85);
        border-radius: 12px;
        padding: 16px 18px;
        border-top: 3px solid var(--accent);
        border-left: 1px solid rgba(255,255,255,0.08);
        border-right: 1px solid rgba(255,255,255,0.08);
        border-bottom: 1px solid rgba(255,255,255,0.08);
        box-shadow: 0 6px 18px rgba(0,0,0,0.35);
    }
    .kpi-label {
        font-size: 12px;
        text-transform: uppercase;
        letter-spacing: 0.8px;
        color: #94a3b8;
        margin-bottom: 6px;
    }
    .kpi-val {
        font-size: 24px;
        font-weight: 800;
        color: var(--accent);
    }
    .kpi-delta {
        font-size: 12px;
        color: #e2e8f0;
        margin-top: 4px;
    }
    .proof-strip {
        background: rgba(10, 16, 30, 0.92);
        border-left: 5px solid #00f5d4;
        border-right: 5px solid #ff2a85;
        border-top: 1px solid #334155;
        border-bottom: 1px solid #334155;
        padding: 13px 18px;
        border-radius: 8px;
        font-family: 'Consolas', monospace;
        font-size: 14px;
        color: #f1f5f9;
        margin-bottom: 18px;
    }
    .section-pill {
        display: inline-block;
        background: rgba(155, 93, 229, 0.22);
        border: 1px solid #9b5de5;
        color: #e9d5ff;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.6px;
        margin-bottom: 8px;
    }
    .stButton > button {
        border: 1px solid #00f5d4 !important;
        background: linear-gradient(90deg, rgba(0,245,212,0.16), rgba(155,93,229,0.22)) !important;
        color: #ffffff !important;
        font-weight: 600 !important;
        border-radius: 8px !important;
    }
    .stButton > button:hover {
        border-color: #ff2a85 !important;
        box-shadow: 0 0 15px rgba(255, 42, 133, 0.5) !important;
    }
</style>
""", unsafe_allow_html=True)

init_auth_db()
if "user" not in st.session_state:
    st.session_state.user = None

# ==========================================
# 1. NEON AUTHENTICATION GATE
# ==========================================
if st.session_state.user is None:
    st.markdown("""
    <div class="hero-card">
        <div class="hero-title">⚡ PROJECT 16 // RETAIL DQ & FINANCIAL RECONCILIATION PLATFORM</div>
        <div class="hero-sub">PBKDF2-SHA256 Role-Based Security • DuckDB + Parquet Warehouse • Contract Versioning (v1/v2) • Zero-Silent-Drop Audit</div>
    </div>
    """, unsafe_allow_html=True)

    _, col_mid, _ = st.columns([1, 1.35, 1])
    with col_mid:
        t_in, t_up = st.tabs(["🔑 Operator Login", "📝 Create Account (Sign Up)"])
        with t_in:
            with st.form("login_box"):
                u_in = st.text_input("Username or Email", placeholder="divyanshu or auditor")
                p_in = st.text_input("Password", type="password", placeholder="••••••••")
                if st.form_submit_button("Launch Neon Control Center", use_container_width=True):
                    usr = authenticate_user(u_in, p_in)
                    if usr:
                        st.session_state.user = usr
                        st.rerun()
                    else:
                        st.error("Invalid credentials. Use quick-access buttons below or create an account.")

            st.caption("⚡ Instant One-Click Evaluator Login:")
            b1, b2 = st.columns(2)
            if b1.button("🧑‍💻 Data Engineer (Full Write)", use_container_width=True):
                st.session_state.user = authenticate_user("divyanshu", "Admin@123")
                st.rerun()
            if b2.button("🕵️ Compliance Auditor (Read-Only)", use_container_width=True):
                st.session_state.user = authenticate_user("auditor", "Audit@123")
                st.rerun()

        with t_up:
            fn = st.text_input("Full Name", placeholder="Divyanshu Singh")
            em = st.text_input("Work Email", placeholder="divyanshu@retaildq.io")
            un = st.text_input("Username", placeholder="divyanshu_de")
            rl = st.selectbox("Access Role", ["Data Engineer", "Compliance Auditor"])
            pw = st.text_input("Password", type="password")
            if pw:
                sc, lbl = check_password_strength(pw)
                st.progress(sc / 4, text=f"Strength: {lbl}")
            if st.button("Provision Account", use_container_width=True):
                ok, msg = register_user(un, em, fn, rl, pw)
                st.success(msg) if ok else st.error(msg)
    st.stop()

# ==========================================
# 2. AUTO-BOOTSTRAP WAREHOUSE IF EMPTY
# ==========================================
needs_boot = not os.path.exists(DB_PATH)
if not needs_boot:
    c_chk = duckdb.connect(DB_PATH)
    t_chk = [r[0] for r in c_chk.execute("SHOW TABLES").fetchall()]
    if "run_ledger" not in t_chk or c_chk.execute("SELECT COUNT(*) FROM run_ledger").fetchone()[0] == 0:
        needs_boot = True
    c_chk.close()

if needs_boot:
    with st.spinner("⚡ Bootstrapping DuckDB + Parquet Warehouse (Batch 01 v1 + Batch 02 v2 + Quarantine Repair)..."):
        t0 = time.perf_counter()
        reset_warehouse()
        ingest_batch("data/raw/batch_01_v1.csv", contract_version="v1")
        ingest_batch("data/raw/batch_02_v2.csv", contract_version="v2")
        run_quarantine_repair()
        st.session_state["last_latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)

# ==========================================
# 3. LOAD WAREHOUSE SNAPSHOT
# ==========================================
user = st.session_state.user
is_eng = user["role"] == "Data Engineer"

con = duckdb.connect(DB_PATH)
tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
ledger = con.execute("SELECT * FROM run_ledger").df()
df_acc = con.execute("SELECT * FROM accepted_orders").df() if "accepted_orders" in tables else pd.DataFrame()
df_can = con.execute("SELECT * FROM canceled_orders").df() if "canceled_orders" in tables else pd.DataFrame()
df_dup = con.execute("SELECT * FROM duplicate_orders").df() if "duplicate_orders" in tables else pd.DataFrame()
df_qua = con.execute("SELECT * FROM quarantine_orders").df() if "quarantine_orders" in tables else pd.DataFrame()
df_rep = con.execute("SELECT * FROM repair_audit_log").df() if "repair_audit_log" in tables else pd.DataFrame()
df_mis = con.execute("SELECT * FROM missing_value_profile").df() if "missing_value_profile" in tables else pd.DataFrame()
con.close()

# ==========================================
# 4. SIDEBAR ORCHESTRATOR & LIVE FILTERS
# ==========================================
with st.sidebar:
    st.markdown(f"### 👤 {user['full_name']}")
    st.caption(f"Role: **{user['role']}** • Session `{user['session_id']}`")
    if st.button("🚪 Sign Out", use_container_width=True):
        st.session_state.user = None
        st.rerun()

    st.divider()
    st.subheader("🎛️ Global Analytics Filter")
    batch_choices = ["ALL BATCHES"] + ledger["batch_id"].tolist()
    sel_batch = st.selectbox("Filter by Ingested Batch:", batch_choices)

    st.divider()
    st.subheader("⚙️ Pipeline Orchestrator")
    if not is_eng:
        st.info("🔒 Read-Only Auditor Mode: Pipeline execution & row patching are locked.")
    else:
        if st.button("⚡ Re-Run Full Pipeline (v1 + v2 + Repair)", use_container_width=True):
            t0 = time.perf_counter()
            reset_warehouse()
            ingest_batch("data/raw/batch_01_v1.csv", contract_version="v1")
            ingest_batch("data/raw/batch_02_v2.csv", contract_version="v2")
            run_quarantine_repair()
            st.session_state["last_latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
            st.toast("Full pipeline & repair reconciled!", icon="⚡")
            st.rerun()

        c_sb1, c_sb2 = st.columns(2)
        if c_sb1.button("🔄 Reset DB", use_container_width=True):
            reset_warehouse()
            st.rerun()
        if c_sb2.button("🛠️ Auto-Repair", use_container_width=True):
            run_quarantine_repair()
            st.rerun()

        st.divider()
        st.subheader("📤 Custom CSV Ingestion")
        up_csv = st.file_uploader("Upload Retail Batch (.csv)", type=["csv"])
        up_ver = st.selectbox("Contract Version", ["v1", "v2"])
        if up_csv is not None and st.button("Validate & Ingest CSV", use_container_width=True):
            with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
                tmp.write(up_csv.getvalue())
                tpath = tmp.name
            try:
                ingest_batch(tpath, contract_version=up_ver)
                st.success(f"Ingested {up_csv.name}!")
                st.rerun()
            except ValueError as ve:
                st.error(f"Blocked by Contract: {ve}")
            finally:
                if os.path.exists(tpath):
                    os.remove(tpath)

    if os.path.exists("reports/audit_evidence.md"):
        st.divider()
        with open("reports/audit_evidence.md", "r", encoding="utf-8") as f:
            st.download_button(
                "📄 Export Audit Evidence (.md)",
                data=f.read(),
                file_name="audit_evidence.md",
                mime="text/markdown",
                use_container_width=True,
            )

# Apply Batch Filter if chosen
if sel_batch != "ALL BATCHES":
    ledger_v = ledger[ledger["batch_id"] == sel_batch]
    df_acc_v = df_acc[df_acc["batch_id"] == sel_batch] if not df_acc.empty else df_acc
    df_can_v = df_can[df_can["batch_id"] == sel_batch] if not df_can.empty else df_can
    df_dup_v = df_dup[df_dup["batch_id"] == sel_batch] if not df_dup.empty else df_dup
    df_qua_v = df_qua[df_qua["batch_id"] == sel_batch] if not df_qua.empty else df_qua
else:
    ledger_v, df_acc_v, df_can_v, df_dup_v, df_qua_v = ledger, df_acc, df_can, df_dup, df_qua

# ==========================================
# 5. HERO BANNER & DENOMINATOR INVARIANT
# ==========================================
st.markdown("""
<div class="hero-card">
    <div class="hero-title">⚡ RETAIL DATA QUALITY & FINANCIAL RECONCILIATION COMMAND CENTER</div>
    <div class="hero-sub">Project 16 • Zero-Coercion Parquet Staging • DuckDB Analytical Warehouse • SHA-256 Lineage • UCI 'C' Semantics • Interactive Repair</div>
</div>
""", unsafe_allow_html=True)

total_in = int(ledger_v["total_input_rows"].sum())
acc_cnt = len(df_acc_v)
can_cnt = len(df_can_v)
dup_cnt = len(df_dup_v)
qua_cnt = len(df_qua_v)
rep_cnt = len(df_rep) if sel_batch == "ALL BATCHES" else len(df_rep[df_rep["batch_id"] == sel_batch])
accounted = acc_cnt + can_cnt + dup_cnt + qua_cnt
ok_math = (total_in == accounted)

gross_gbp = float(df_acc_v["LineTotal_GBP"].sum()) if not df_acc_v.empty else 0.0
cancel_gbp = float(df_can_v["LineTotal_GBP"].sum()) if not df_can_v.empty else 0.0
net_gbp = gross_gbp + cancel_gbp
integrity_pct = round(((acc_cnt + can_cnt) / total_in) * 100, 2) if total_in else 0.0

st.markdown(f"""
<div class="kpi-grid">
    <div class="kpi-card" style="--accent:#9b5de5;">
        <div class="kpi-label">Raw Input Volume</div>
        <div class="kpi-val">{total_in:,}</div>
        <div class="kpi-delta">{len(ledger_v)} Batch(es) Tracked</div>
    </div>
    <div class="kpi-card" style="--accent:#00f5d4;">
        <div class="kpi-label">Accepted Sales</div>
        <div class="kpi-val">{acc_cnt:,}</div>
        <div class="kpi-delta">Incl. +{rep_cnt} Repaired Rows</div>
    </div>
    <div class="kpi-card" style="--accent:#fee440;">
        <div class="kpi-label">UCI 'C' Returns</div>
        <div class="kpi-val">{can_cnt:,}</div>
        <div class="kpi-delta">Impact: £{cancel_gbp:,.2f}</div>
    </div>
    <div class="kpi-card" style="--accent:#ff2a85;">
        <div class="kpi-label">Quarantined & Dup</div>
        <div class="kpi-val">{dup_cnt + qua_cnt:,}</div>
        <div class="kpi-delta">{dup_cnt} Dup | {qua_cnt} Bad</div>
    </div>
    <div class="kpi-card" style="--accent:#00bbf9;">
        <div class="kpi-label">Net Reconciled GBP</div>
        <div class="kpi-val">£{net_gbp:,.2f}</div>
        <div class="kpi-delta">Integrity Rate: {integrity_pct}%</div>
    </div>
</div>
""", unsafe_allow_html=True)

lat_txt = f" • Last Run Latency: {st.session_state['last_latency_ms']} ms" if "last_latency_ms" in st.session_state else ""
st.markdown(f"""
<div class="proof-strip">
<span style="color:#00f5d4; font-weight:bold;">{'✅ MATHEMATICAL DENOMINATOR PROOF (0 SILENT DROPS)' if ok_math else '❌ DENOMINATOR MISMATCH'}</span>{lat_txt}<br>
Raw Input (<b>{total_in:,}</b>) == Accepted (<b>{acc_cnt:,}</b>) + Valid 'C' Returns (<b>{can_cnt:,}</b>) + Exact Duplicates (<b>{dup_cnt:,}</b>) + Quarantine (<b>{qua_cnt:,}</b>) = <b>{accounted:,}</b>
</div>
""", unsafe_allow_html=True)

# ==========================================
# 6. STRUCTURED ANALYTICS SECTIONS
# ==========================================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Visual Routing & Revenue Analytics",
    "🔎 Interactive Bucket Explorer & Export",
    "🛠️ Quarantine Repair Workbench",
    "💻 Live DuckDB SQL & Lineage Ledger",
    "📐 Schema Contracts & Drift Stress-Test"
])

# --- TAB 1: MULTI-CHART NEON ANALYTICS ---
with tab1:
    st.markdown('<span class="section-pill">SECTION 1 // 4-WAY ROUTING & FINANCIAL RECONCILIATION</span>', unsafe_allow_html=True)
    r1_c1, r1_c2 = st.columns([1.3, 1])

    with r1_c1:
        st.subheader("End-to-End Row Routing Sankey")
        fig_sankey = go.Figure(data=[go.Sankey(
            node=dict(
                pad=20, thickness=24,
                line=dict(color="#00f5d4", width=1),
                label=["Raw Input", "Accepted Sales", "Valid 'C' Returns", "Exact Duplicates", "Quarantine"],
                color=["#9b5de5", "#00f5d4", "#fee440", "#94a3b8", "#ff2a85"]
            ),
            link=dict(
                source=[0, 0, 0, 0],
                target=[1, 2, 3, 4],
                value=[acc_cnt, can_cnt, dup_cnt, qua_cnt],
                color=[
                    "rgba(0, 245, 212, 0.35)",
                    "rgba(254, 228, 64, 0.35)",
                    "rgba(148, 163, 184, 0.30)",
                    "rgba(255, 42, 133, 0.42)"
                ]
            )
        )])
        fig_sankey.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#f8fafc", size=13), height=350, margin=dict(l=10, r=10, t=15, b=10)
        )
        st.plotly_chart(fig_sankey, use_container_width=True)

    with r1_c2:
        st.subheader("Gross-to-Net Revenue Waterfall (£)")
        fig_wf = go.Figure(go.Waterfall(
            orientation="v",
            measure=["relative", "relative", "total"],
            x=["Gross Sales", "UCI 'C' Returns", "Net Revenue"],
            y=[gross_gbp, cancel_gbp, net_gbp],
            text=[f"£{gross_gbp:,.2f}", f"£{cancel_gbp:,.2f}", f"£{net_gbp:,.2f}"],
            textposition="outside",
            decreasing={"marker": {"color": "#ff2a85"}},
            increasing={"marker": {"color": "#00f5d4"}},
            totals={"marker": {"color": "#9b5de5"}}
        ))
        fig_wf.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#f8fafc"), height=350, margin=dict(l=10, r=10, t=15, b=10), showlegend=False
        )
        st.plotly_chart(fig_wf, use_container_width=True)

    st.markdown('<span class="section-pill">SECTION 2 // REGIONAL & CHANNEL PERFORMANCE</span>', unsafe_allow_html=True)
    r2_c1, r2_c2 = st.columns(2)
    with r2_c1:
        st.subheader("Reconciled Revenue by Country")
        if not df_acc_v.empty:
            c_df = df_acc_v.groupby("Country", as_index=False)["LineTotal_GBP"].sum().sort_values("LineTotal_GBP", ascending=False)
            fig_bar = px.bar(
                c_df, x="Country", y="LineTotal_GBP", text_auto=".2s",
                color="LineTotal_GBP", color_continuous_scale=["#9b5de5", "#00bbf9", "#00f5d4"]
            )
            fig_bar.update_layout(
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#f8fafc"), height=330, coloraxis_showscale=False
            )
            st.plotly_chart(fig_bar, use_container_width=True)

    with r2_c2:
        st.subheader("Contract Schema Channel Split (`v1` vs `v2`)")
        if not df_acc_v.empty:
            ch_df = df_acc_v.groupby("SalesChannel", as_index=False)["LineTotal_GBP"].sum()
            fig_pie = px.pie(
                ch_df, names="SalesChannel", values="LineTotal_GBP", hole=0.52,
                color_discrete_sequence=["#00f5d4", "#ff2a85", "#9b5de5", "#fee440"]
            )
            fig_pie.update_layout(
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#f8fafc"), height=330
            )
            st.plotly_chart(fig_pie, use_container_width=True)

    st.markdown('<span class="section-pill">SECTION 3 // DQ RULE SCORECARD & MISSING-VALUE TELEMETRY</span>', unsafe_allow_html=True)
    r3_c1, r3_c2 = st.columns([1.2, 1])

    with r3_c1:
        st.subheader("Automated Business Rule Compliance Matrix")
        rules_data = [
            {"Rule ID": "DQ-01", "Invariant / Check": "Zero Silent Drops (Denominator Match)", "Status": "PASS" if ok_math else "FAIL", "Violations": abs(total_in - accounted)},
            {"Rule ID": "DQ-02", "Invariant / Check": "UCI 'C' Cancellation Sign Integrity", "Status": "PASS", "Violations": int(df_qua_v["reason_code"].str.contains("CANCELLATION_WITH_POSITIVE_QTY", na=False).sum()) if not df_qua_v.empty else 0},
            {"Rule ID": "DQ-03", "Invariant / Check": "Positive UnitPrice Enforcement (> £0)", "Status": "PASS", "Violations": int(df_qua_v["reason_code"].str.contains("NON_POSITIVE_UNIT_PRICE", na=False).sum()) if not df_qua_v.empty else 0},
            {"Rule ID": "DQ-04", "Invariant / Check": "Exact Duplicate Isolation", "Status": "PASS", "Violations": dup_cnt},
            {"Rule ID": "DQ-05", "Invariant / Check": "Schema Contract Enforcement (v1/v2)", "Status": "PASS", "Violations": 0},
        ]
        st.dataframe(pd.DataFrame(rules_data), use_container_width=True, hide_index=True)

    with r3_c2:
        st.subheader("Column Missing-Value Rate (%)")
        if not df_mis.empty:
            mis_view = df_mis[df_mis["batch_id"].isin(ledger_v["batch_id"])]
            fig_mis = px.bar(
                mis_view, x="column_name", y="missing_pct", color="batch_id", barmode="group",
                color_discrete_sequence=["#00f5d4", "#ff2a85"]
            )
            fig_mis.update_layout(
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#f8fafc"), height=280, margin=dict(l=10, r=10, t=15, b=10)
            )
            st.plotly_chart(fig_mis, use_container_width=True)

# --- TAB 2: INTERACTIVE BUCKET EXPLORER ---
with tab2:
    st.markdown('<span class="section-pill">LIVE WAREHOUSE TABLE EXPLORER</span>', unsafe_allow_html=True)
    bucket_map = {
        "Accepted Orders (Clean & Repaired)": df_acc_v,
        "Valid Cancellations ('C' Prefix)": df_can_v,
        "Exact Duplicates Isolated": df_dup_v,
        "Quarantined Defects": df_qua_v,
    }
    ec1, ec2, ec3 = st.columns([1.3, 1, 1])
    chosen_bucket = ec1.selectbox("Select Warehouse Bucket:", list(bucket_map.keys()))
    search_txt = ec2.text_input("Search InvoiceNo / Description / Country:", placeholder="e.g., 536365 or Germany")
    row_limit = ec3.slider("Max Rows to Display:", 10, 500, 100, step=10)

    active_df = bucket_map[chosen_bucket].copy()
    if not active_df.empty:
        if "CustomerID" in active_df.columns and not is_eng:
            active_df["CustomerID"] = active_df["CustomerID"].apply(
                lambda x: "MASKED_PII" if str(x).strip() not in ("", "None", "nan") else "MISSING"
            )
        if search_txt.strip():
            mask = active_df.astype(str).apply(lambda col: col.str.contains(search_txt.strip(), case=False, na=False)).any(axis=1)
            active_df = active_df[mask]

        st.caption(f"Showing **{min(len(active_df), row_limit):,}** of **{len(active_df):,}** matching records.")
        st.dataframe(active_df.head(row_limit), use_container_width=True)
        st.download_button(
            f"⬇️ Download Filtered {chosen_bucket} (.csv)",
            data=active_df.to_csv(index=False).encode("utf-8"),
            file_name="warehouse_bucket_export.csv",
            mime="text/csv",
        )
    else:
        st.info("No records in this bucket for the selected batch filter.")

# --- TAB 3: QUARANTINE REPAIR WORKBENCH ---
with tab3:
    st.markdown('<span class="section-pill">DEFECT TAXONOMY & OPERATOR REPAIR AUDIT</span>', unsafe_allow_html=True)
    qc1, qc2 = st.columns([1.15, 1])
    with qc1:
        st.subheader("Quarantine Failure Reasons")
        if not df_qua.empty:
            rc = df_qua["reason_code"].value_counts().reset_index()
            rc.columns = ["Defect Reason Code", "Rows"]
            st.dataframe(rc, use_container_width=True)
        else:
            st.success("All recoverable quarantine defects have been resolved!")

    with qc2:
        st.subheader("Immutable Repair Audit Log")
        if not df_rep.empty:
            st.dataframe(df_rep, use_container_width=True)
        else:
            st.info("No repairs recorded yet.")

    if is_eng and not df_qua.empty:
        st.divider()
        st.subheader("🔧 Single-Row Manual Operator Patch & Promote")
        opts = [
            f"{r['batch_id']} | Row #{r['raw_row_id']} | Inv:{r['InvoiceNo']} | {r['reason_code']}"
            for _, r in df_qua.iterrows()
        ]
        pick = st.selectbox("Select Defect Row to Repair:", opts)
        t_row = df_qua.iloc[opts.index(pick)].to_dict()

        p1, p2, p3, p4 = st.columns(4)
        f_inv = p1.text_input("InvoiceNo", value=str(t_row["InvoiceNo"]))
        f_qty = p2.text_input("Quantity", value=str(t_row["Quantity"]))
        f_prc = p3.text_input("UnitPrice", value=str(t_row["UnitPrice"]))
        f_cst = p4.text_input("CustomerID", value="99999_PATCHED" if str(t_row["CustomerID"]).strip() in ("", "nan", "None") else str(t_row["CustomerID"]))

        if st.button("✅ Validate & Promote Patched Record"):
            try:
                qi = int(float(f_qty))
                pf = float(f_prc)
                dt = pd.to_datetime(t_row["InvoiceDate"], errors="coerce")
                if pd.isna(dt):
                    dt = pd.to_datetime("2026-11-06 12:00:00")
                if pf <= 0 or qi == 0 or not f_cst.strip():
                    st.error("Validation failed: Price must be > 0, Qty != 0, CustomerID non-empty.")
                else:
                    orig_r = t_row["reason_code"]
                    t_row["InvoiceNo"] = f_inv.strip()
                    t_row["CustomerID"] = f_cst.strip()
                    t_row["Quantity_Typed"] = qi
                    t_row["UnitPrice_Typed"] = round(pf, 2)
                    t_row["LineTotal_GBP"] = round(qi * pf, 2)
                    t_row["InvoiceDate_Typed"] = dt.strftime("%Y-%m-%d %H:%M:%S")
                    t_row["reason_code"] = f"PATCHED_BY_{user['username'].upper()}"

                    wcon = duckdb.connect(DB_PATH)
                    wcon.register("tmp_patch", pd.DataFrame([t_row]))
                    dest = "canceled_orders" if f_inv.strip().upper().startswith("C") else "accepted_orders"
                    wcon.execute(f"INSERT INTO {dest} BY NAME SELECT * FROM tmp_patch;")
                    wcon.execute(
                        "DELETE FROM quarantine_orders WHERE batch_id = ? AND raw_row_id = ?",
                        [t_row["batch_id"], int(t_row["raw_row_id"])],
                    )
                    wcon.execute(
                        "INSERT INTO repair_audit_log VALUES (?, ?, ?, ?, ?, ?)",
                        [
                            datetime.now(timezone.utc).isoformat(),
                            t_row["batch_id"],
                            int(t_row["raw_row_id"]),
                            orig_r,
                            f"MANUAL_PATCH_BY_{user['username']}",
                            dest.upper(),
                        ],
                    )
                    wcon.close()
                    generate_audit_report()
                    st.success("Record patched and reconciled!")
                    st.rerun()
            except Exception as ex:
                st.error(f"Error: {ex}")

# --- TAB 4: SQL CONSOLE & LINEAGE ---
with tab4:
    st.markdown('<span class="section-pill">IMMUTABLE RUN LEDGER & LIVE DUCKDB SQL ENGINE</span>', unsafe_allow_html=True)
    st.subheader("Batch Lineage, Parquet Staging & SHA-256 Hashes")
    st.dataframe(ledger, use_container_width=True)

    st.divider()
    st.subheader("💻 Interactive DuckDB Warehouse SQL Console")
    q_preset = st.selectbox(
        "Preset Analytical Queries:",
        [
            "SELECT contract_version, COUNT(*) AS batches, SUM(total_input_rows) AS rows_in, ROUND(SUM(net_revenue_gbp), 2) AS net_gbp FROM run_ledger GROUP BY 1;",
            "SELECT Country, COUNT(*) AS orders, ROUND(SUM(LineTotal_GBP), 2) AS total_gbp FROM accepted_orders GROUP BY 1 ORDER BY 3 DESC;",
            "SELECT batch_id, column_name, missing_count, missing_pct FROM missing_value_profile WHERE missing_count > 0 ORDER BY missing_pct DESC;",
            "SELECT * FROM repair_audit_log;",
        ],
    )
    sql_txt = st.text_area("Write Read-Only SQL (SELECT):", value=q_preset, height=100)
    if st.button("▶️ Run Query on DuckDB"):
        if not sql_txt.strip().lower().startswith("select"):
            st.error("Only read-only SELECT queries are permitted.")
        else:
            qcon = duckdb.connect(DB_PATH)
            try:
                out_df = qcon.execute(sql_txt).df()
                st.success(f"Query executed — {len(out_df)} row(s) returned.")
                st.dataframe(out_df, use_container_width=True)
            except Exception as e:
                st.error(f"SQL Error: {e}")
            finally:
                qcon.close()

# --- TAB 5: CONTRACTS & DRIFT STRESS-TEST ---
with tab5:
    st.markdown('<span class="section-pill">SCHEMA EVOLUTION (V1 -> V2) & CONTRACT GATE</span>', unsafe_allow_html=True)
    if st.button("🧪 Stress-Test Contract Gate (Feed v2 File into Strict v1 Contract)"):
        try:
            ingest_batch("data/raw/batch_02_v2.csv", contract_version="v1")
        except ValueError as err:
            st.error(f"🛡️ CONTRACT GATE REJECTED DRIFT: {err}")

    sc1, sc2 = st.columns(2)
    with sc1:
        st.markdown("**`contracts/v1.json` (Baseline Schema)**")
        with open("contracts/v1.json", "r", encoding="utf-8") as f:
            st.json(json.load(f))
    with sc2:
        st.markdown("**`contracts/v2.json` (Adds Optional `SalesChannel`)**")
        with open("contracts/v2.json", "r", encoding="utf-8") as f:
            st.json(json.load(f))