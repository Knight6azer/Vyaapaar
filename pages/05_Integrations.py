"""
05_Integrations.py — BGAI Integration Metadata & Demo Simulation
================================================================
Manages local integration metadata records (NOT live OAuth/API provider sync)
and generates clearly labelled synthetic demo data for local evaluation.
"""
import html
import random
from datetime import datetime, timedelta

import streamlit as st

from backend import crud, database, ml_engine, schemas

# ── Auth Guard ──────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.warning("🔒 Please login from the main page.")
    st.stop()

st.title("🔌 Integrations (Demo Metadata)")
st.caption(
    "This page stores local integration metadata and provides synthetic demo generators. "
    "Live third-party OAuth authentication and API synchronization are not implemented."
)

st.info(
    "**Truthfulness notice:** Saving an entry below records local metadata only — "
    "it does not authenticate with or pull data from Salesforce, HubSpot, Slack, Google Sheets, Stripe, or Zapier."
)

user_id = st.session_state["user"]["id"]
with database.get_db_session() as db:
    integrations = crud.get_integrations(db, user_id)

# ── Saved Metadata Entries ───────────────────────────────────────────────────
st.markdown("### 📋 Saved Integration Metadata")
if integrations:
    for integ in integrations:
        status_color = "#34d399" if integ.is_active else "#f87171"
        status_label = "ENABLED (METADATA)" if integ.is_active else "PAUSED (METADATA)"
        source = (
            str(integ.config.get("source", "marketplace"))
            if isinstance(integ.config, dict)
            else "marketplace"
        )

        col_icon, col_info, col_btn = st.columns([1, 4, 2])
        with col_icon:
            symbol = "●" if integ.is_active else "○"
            st.markdown(f"""
            <div style="background:rgba(15, 23, 42, 0.4); border-radius:12px; height:50px;
                        display:flex; align-items:center; justify-content:center; border:1px solid rgba(139, 92, 246, 0.2);">
                <div style="color:{status_color}; font-size:1.4rem;">{symbol}</div>
            </div>""", unsafe_allow_html=True)
        with col_info:
            st.markdown(f"**{html.escape(integ.service)}**")
            st.caption(f"Status: {status_label} • Source: {source} • Live sync: Not configured")
        with col_btn:
            if st.button("Toggle Flag", key=f"tg_{integ.id}", use_container_width=True):
                with database.get_db_session() as db_tg:
                    crud.toggle_integration(db_tg, integ.id, user_id)
                st.rerun()
else:
    st.info("No integration metadata entries saved yet.")

st.divider()

# ── Marketplace Catalog ───────────────────────────────────────────────────────
st.markdown("### 🛒 Catalog (Simulated Metadata Only)")

MARKETPLACE = {
    "Salesforce":    {"icon": "☁️", "color": "#00a1e0", "desc": "Planned CRM sync (metadata placeholder only)."},
    "HubSpot":       {"icon": "🧲", "color": "#ff7a59", "desc": "Planned marketing flows (metadata placeholder only)."},
    "Slack":         {"icon": "💬", "color": "#4a154b", "desc": "Planned alert webhook (metadata placeholder only)."},
    "Google Sheets": {"icon": "📂", "color": "#34a853", "desc": "Planned sheet sync (metadata placeholder only)."},
    "Stripe":        {"icon": "💳", "color": "#635bff", "desc": "Planned billing pull (metadata placeholder only)."},
    "Zapier":        {"icon": "⚡", "color": "#ff4a00", "desc": "Planned automation hook (metadata placeholder only)."},
}

saved_names = {i.service for i in integrations}
m_cols = st.columns(3)

for idx, (name, info) in enumerate(MARKETPLACE.items()):
    with m_cols[idx % 3]:
        is_saved = name in saved_names
        border = info["color"] if is_saved else "rgba(139, 92, 246, 0.1)"
        label = "METADATA SAVED (DEMO)" if is_saved else "NOT CONFIGURED"
        color = "#f59e0b" if is_saved else "#818cf8"
        st.markdown(f"""
        <div style="border:1px solid {border}; background:rgba(15, 23, 42, 0.6);
                    border-radius:14px; padding:1.2rem; text-align:center; margin-bottom:1rem;
                    min-height:160px; backdrop-filter:blur(10px);">
            <div style="font-size:2rem; margin-bottom:0.5rem;">{info['icon']}</div>
            <div style="font-weight:700; color:#f1f5f9; font-size:0.95rem;">{html.escape(name)}</div>
            <div style="color:#94a3b8; font-size:0.75rem; margin-top:0.4rem; min-height:36px;">{html.escape(info['desc'])}</div>
            <div style="margin-top:0.8rem; font-size:0.75rem; font-weight:600; color:{color}">
                {label}
            </div>
        </div>""", unsafe_allow_html=True)
        if not is_saved:
            if st.button(f"Save {name} Metadata", key=f"init_{name}", use_container_width=True):
                with database.get_db_session() as db_add:
                    crud.create_integration(
                        db_add,
                        schemas.IntegrationCreate(
                            service=name,
                            config={"source": "marketplace", "mode": "metadata_only"},
                        ),
                        user_id,
                    )
                st.toast(f"Saved local metadata for {name} (not a live connection).")
                st.rerun()

st.divider()

# ── Simulation Controls ────────────────────────────────────────────────────────
st.markdown("### ⚡ Synthetic Demo Data Generators")
st.caption("Generates clearly labelled synthetic records in your local account for testing.")

q_c1, q_c2 = st.columns(2)

with q_c1:
    if st.button("🎲 Generate 15 Synthetic Records", use_container_width=True):
        with database.get_db_session() as db_sim:
            for _ in range(15):
                t = random.choice(["Sales", "Marketing", "Finance", "HR"])
                val = random.randint(500, 100000)
                reg = random.choice(["North", "South", "East", "West", "Intl"])
                d = datetime.now() - timedelta(days=random.randint(0, 90))
                payload = {
                    "region": reg,
                    "value": val,
                    "date": str(d.date()),
                    "synthetic": True,
                    "values": [{"date": str(d.date()), "value": val}],
                }
                crud.create_business_data(
                    db_sim,
                    schemas.BusinessDataCreate(
                        data_type=t,
                        data=payload,
                        description="[SYNTHETIC DEMO] Generated record",
                    ),
                    user_id,
                )
        st.success("Generated 15 synthetic demo records.")

with q_c2:
    if st.button("🚀 Simulate 5 Demo Predictions", use_container_width=True):
        models_pool = ["Linear Regression", "Random Forest", "Gradient Boosting"]
        demo_payload = {
            "values": [
                {"x": i, "y": 100 + i * 20 + random.randint(-5, 5)}
                for i in range(1, 13)
            ],
            "target_column": "y",
        }
        succeeded = 0
        failed = 0
        with database.get_db_session() as db_pred_sim:
            for _ in range(5):
                m = random.choice(models_pool)
                res = ml_engine.train_and_predict(m, demo_payload, target_col="y")
                if "error" in res:
                    failed += 1
                else:
                    succeeded += 1
                crud.create_prediction(
                    db_pred_sim,
                    schemas.PredictionCreate(
                        name=f"DEMO — {m}",
                        model_type=m,
                        input_data=demo_payload,
                        target_column="y",
                    ),
                    res,
                    user_id,
                )
        st.success(f"Simulated {succeeded} completed and {failed} failed demo prediction runs.")
