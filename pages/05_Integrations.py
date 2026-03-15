"""
05_Integrations.py — BGAI Integration Marketplace
=================================================
Simulates a connectivity hub for third-party services, providing 
hooks for data ingestion, alerting, and marketplace expansions.
"""
import random
from datetime import datetime, timedelta
import streamlit as st
from backend import database, crud, schemas

# ── Auth Guard ──────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.warning("🔒 Please login from the main page.")
    st.stop()

st.title("🔌 Integrations")
st.caption("Manage connectivity to external platforms and simulate data flows in real-time.")

user_id = st.session_state["user"]["id"]
db = database.SessionLocal()
try:
    integrations = crud.get_integrations(db, user_id)
finally:
    db.close()

# ── Active Connections ────────────────────────────────────────────────────────
st.markdown("### 🔗 Active Connections")
if integrations:
    for integ in integrations:
        status_color = "#34d399" if integ.is_active else "#f87171"
        status_label = "ACTIVE" if integ.is_active else "PAUSED"
        
        col_icon, col_info, col_btn = st.columns([1, 4, 2])
        with col_icon:
            st.markdown(f"""
            <div style="background:rgba(15, 23, 42, 0.4); border-radius:12px; height:50px; 
                        display:flex; align-items:center; justify-content:center; border:1px solid rgba(139, 92, 246, 0.2);">
                <div style="color:{status_color}; font-size:1.4rem;">{'●' if integ.is_active else '○'}</div>
            </div>""", unsafe_allow_html=True)
        with col_info:
            st.markdown(f"**{integ.service}**")
            st.caption(f"Status: {status_label} • Connected via {integ.config.get('source', 'Core API').capitalize()}")
        with col_btn:
            if st.button("Toggle Service", key=f"tg_{integ.id}", use_container_width=True):
                db_tg = database.SessionLocal()
                crud.toggle_integration(db_tg, integ.id, user_id)
                db_tg.close()
                st.rerun()
else:
    st.info("No active integrations found. Explore the Marketplace below.")

st.divider()

# ── Marketplace ───────────────────────────────────────────────────────────────
st.markdown("### 🛒 Integration Marketplace")
st.caption("Expand your BGAI ecosystem with deep integrations.")

MARKETPLACE = {
    "Salesforce":    {"icon": "☁️",  "color": "#00a1e0", "desc": "CRM sync & lead ingestion."},
    "HubSpot":       {"icon": "🧲",  "color": "#ff7a59", "desc": "Marketing automation & flows."},
    "Slack":         {"icon": "💬",  "color": "#4a154b", "desc": "Real-time prediction alerts."},
    "Google Sheets": {"icon": "📂",  "color": "#34a853", "desc": "Direct spreadsheet bidirectional sync."},
    "Stripe":        {"icon": "💳",  "color": "#635bff", "desc": "Revenue & churn analytics pull."},
    "Zapier":        {"icon": "⚡",  "color": "#ff4a00", "desc": "Global automation over 5k apps."},
}

connected_names = {i.service for i in integrations}
m_cols = st.columns(3)

for idx, (name, info) in enumerate(MARKETPLACE.items()):
    with m_cols[idx % 3]:
        is_conn = name in connected_names
        border = info["color"] if is_conn else "rgba(139, 92, 246, 0.1)"
        st.markdown(f"""
        <div style="border:1px solid {border}; background:rgba(15, 23, 42, 0.6);
                    border-radius:14px; padding:1.2rem; text-align:center; margin-bottom:1rem;
                    min-height:160px; backdrop-filter:blur(10px);">
            <div style="font-size:2rem; margin-bottom:0.5rem;">{info['icon']}</div>
            <div style="font-weight:700; color:#f1f5f9; font-size:0.95rem;">{name}</div>
            <div style="color:#94a3b8; font-size:0.75rem; margin-top:0.4rem; min-height:36px;">{info['desc']}</div>
            <div style="margin-top:0.8rem; font-size:0.8rem; font-weight:600; color:{'#34d399' if is_conn else '#818cf8'}">
                {'✓ CONNECTED' if is_conn else 'AVAILABLE'}
            </div>
        </div>""", unsafe_allow_html=True)
        if not is_conn:
            if st.button(f"Initialize {name}", key=f"init_{name}", use_container_width=True):
                db_add = database.SessionLocal()
                crud.create_integration(db_add, schemas.IntegrationCreate(service=name, config={"source": "marketplace"}), user_id)
                db_add.close()
                st.toast(f"Connected to {name}")
                st.rerun()

st.divider()

# ── Simulation Controls ────────────────────────────────────────────────────────
st.markdown("### ⚡ Data Simulation & QA")
st.caption("Accelerate your testing by populating the BGAI engine with synthetic events.")

q_c1, q_c2 = st.columns(2)

with q_c1:
    if st.button("🎲 Generate Batch of 15 Records", use_container_width=True):
        db_sim = database.SessionLocal()
        try:
            for _ in range(15):
                t = random.choice(["Sales", "Marketing", "Finance", "HR"])
                val = random.randint(500, 100000)
                reg = random.choice(["North", "South", "East", "West", "Intl"])
                d = datetime.now() - timedelta(days=random.randint(0, 90))
                payload = {"region": reg, "value": val, "date": str(d.date()), "values": [{"date": str(d.date()), "value": val}]}
                crud.create_business_data(db_sim, schemas.BusinessDataCreate(data_type=t, data=payload, description="Simulation result"), user_id)
            st.success("Successfully generated 15 business intelligence records.")
        finally: db_sim.close()

with q_c2:
    if st.button("🚀 Simulate 5 Future Predictions", use_container_width=True):
        from backend import ml_engine
        db_pred_sim = database.SessionLocal()
        try:
            models = ["Linear Regression", "Random Forest", "Gradient Boosting"]
            demo_payload = {"values": [{"x": i, "y": 100 + i*20 + random.randint(-5, 5)} for i in range(1, 11)]}
            for _ in range(5):
                m = random.choice(models)
                res = ml_engine.train_and_predict(m, demo_payload)
                crud.create_prediction(db_pred_sim, schemas.PredictionCreate(name=f"SIM — {m}", model_type=m, input_data=demo_payload), res, user_id)
            st.success("Successfully injected 5 predictive simulations into the database.")
        finally: db_pred_sim.close()
