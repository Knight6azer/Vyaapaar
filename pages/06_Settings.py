"""
06_Settings.py — BGAI User Settings & Account Management
=========================================================
Provides administrative controls for profile management, security 
configurations, data auditing, and system information.
"""
import json
import streamlit as st
from backend import database, crud, auth, schemas

# ── Auth Guard ──────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.warning("🔒 Please login from the main page.")
    st.stop()

st.title("⚙️ Settings")
st.caption("Customize your BGAI experience, manage security, and audit your account data.")

user = st.session_state["user"]
user_id = user["id"]

tab_p, tab_s, tab_d, tab_a = st.tabs(["👤  Profile", "🔐  Security", "📊  Data Governance", "ℹ️  System Info"])

# ── Profile Management ────────────────────────────────────────────────────────
with tab_p:
    st.markdown("### Profile Configuration")
    with st.form("profile_settings_form"):
        col1, col2 = st.columns(2)
        with col1:
            n_name    = st.text_input("Display Name", value=user["name"])
            n_email   = st.text_input("Principal Email", value=user["email"], disabled=True)
        with col2:
            n_comp    = st.text_input("Enterprise / Company", value=user.get("company", "") or "")
            n_role    = st.text_input("System Role", value=user.get("role", "user").upper(), disabled=True)
        
        if st.form_submit_button("🛡️ Update Primary Profile", use_container_width=True):
            db_p = database.SessionLocal()
            try:
                upd = crud.update_user(db_p, user_id, schemas.UserUpdate(name=n_name, company=n_comp))
                if upd:
                    st.session_state["user"]["name"] = upd.name
                    st.session_state["user"]["company"] = upd.company or ""
                    st.success("Identity profile synchronized.")
                    st.rerun()
            finally: db_p.close()

    st.markdown(f"""
    <div style="background:rgba(139, 92, 246, 0.05); border:1px solid rgba(139, 92, 246, 0.15);
                border-radius:12px; padding:1.2rem; margin-top:1.5rem;">
        <div style="color:#94a3b8; font-size:0.75rem; letter-spacing:1px; font-weight:700;">METADATA REPOSITORY</div>
        <div style="margin-top:0.8rem; display:flex; justify-content:space-between; align-items:center;">
            <div style="color:#cbd5e1; font-size:0.9rem;">Internal UID: <span style="color:#c084fc;">#{user_id}</span></div>
            <div style="color:#cbd5e1; font-size:0.9rem;">Node Access: <span style="color:#34d399;">PROD-CORE</span></div>
        </div>
    </div>""", unsafe_allow_html=True)

# ── Security & Credentials ───────────────────────────────────────────────────
with tab_s:
    st.markdown("### Security Protocol")
    st.caption("Rotation of primary credentials and session security.")
    
    with st.form("security_rotation_form"):
        c_pw = st.text_input("Current Access Key", type="password")
        n_pw = st.text_input("New Secure Password", type="password")
        v_pw = st.text_input("Verify New Password", type="password")
        
        if st.form_submit_button("🔐 Rotate Credentials", use_container_width=True):
            if n_pw != v_pw:
                st.error("Credential mismatch: Confirmation does not match.")
            else:
                db_s = database.SessionLocal()
                try:
                    db_u = crud.get_user_by_id(db_s, user_id)
                    if db_u and auth.verify_password(c_pw, db_u.password):
                        is_v, msg = auth.validate_password_strength(n_pw)
                        if is_v:
                            crud.change_password(db_s, user_id, n_pw)
                            st.success("Security keys rotated successfully.")
                        else: st.warning(msg)
                    else: st.error("Authentication failed: Current key incorrect.")
                finally: db_s.close()
    
    with st.expander("🔒 Standard Security Requirements"):
        st.markdown("""
        1. Minimum length of **8 characters**
        2. Inclusion of **uppercase & lowercase**
        3. Presence of **numerical digits**
        4. Integration of **specialized characters** (!, @, #, $, etc.)
        """)

# ── Data Governance ──────────────────────────────────────────────────────────
with tab_d:
    st.markdown("### Data Sovereignty")
    st.caption("Manage your organizational data footprint within the BGAI cloud.")
    
    # Export
    st.markdown("#### Cloud Data Export")
    db_d = database.SessionLocal()
    try:
        b_data = crud.get_business_data(db_d, user_id)
        p_data = crud.get_predictions(db_d, user_id)
        
        arc = {
            "entity": {"name": user["name"], "org": user.get("company", "N/A")},
            "inventory": [{"id": r.id, "type": r.data_type, "payload": r.data} for r in b_data],
            "intelligence": [{"id": p.id, "model": p.model_type, "metrics": p.accuracy_score} for p in p_data]
        }
        
        st.download_button(
            "⬇ Secure JSON Archive Export",
            data=json.dumps(arc, indent=2),
            file_name=f"BGAI_Cloud_Archive_{datetime.now().strftime('%Y%H%M')}.json",
            mime="application/json",
            use_container_width=True
        )
    finally: db_d.close()

    st.divider()
    
    # Danger Zone
    st.markdown("#### ☣️ Administrative Danger Zone")
    st.error("Targeted deletion operations cannot be undone.")
    
    with st.expander("⚠️ Critical Data Purge"):
        st.markdown("This will truncate all business intelligence records associated with this UID.")
        v_txt = st.text_input("Type 'CONFIRM_PURGE' to authorize", placeholder="CONFIRM_PURGE")
        if st.button("🔥 Execute Global Purge", type="primary", use_container_width=True):
            if v_txt == "CONFIRM_PURGE":
                db_x = database.SessionLocal()
                try:
                    cnt = crud.delete_all_user_data(db_x, user_id)
                    st.success(f"Operation complete: {cnt} records purged.")
                    st.rerun()
                finally: db_x.close()
            else: st.error("Operational mismatch: Authorization code incorrect.")

# ── System Info Tab ──────────────────────────────────────────────────────────
with tab_a:
    st.markdown("### System Architecture")
    
    st.markdown("""
    <div style="background:rgba(15, 23, 42, 0.4); border:1px solid rgba(139, 92, 246, 0.2);
                border-radius:16px; padding:2rem; backdrop-filter:blur(20px);">
        <div style="font-size:2.2rem; font-weight:900; 
                    background:linear-gradient(90deg, #c084fc, #38bdf8);
                    -webkit-background-clip:text; -webkit-text-fill-color:transparent;
                    margin-bottom:0.5rem;">
            BGAI v3.1.0
        </div>
        <div style="color:#94a3b8; font-size:0.9rem; font-weight:500;">
            Business Growth AI — Enhanced Enterprise Analytics Suite (2026 Edition)
        </div>
    </div>""", unsafe_allow_html=True)
    
    col_l, col_r = st.columns(2)
    with col_l:
        st.markdown("#### Stack Overview")
        st.markdown("""
        | Intelligence Layer | Implementation |
        | :--- | :--- |
        | **Language** | Python 3.13 |
        | **Framework** | Streamlit + FastAPI |
        | **ORM** | SQLAlchemy 2.0 |
        | **Engine** | Scikit-Learn Optimal |
        | **Security** | PBKDF2-SHA256 / JWT |
        """)
    with col_r:
        st.markdown("#### Maintenance Info")
        st.markdown("""
        | Attribute | Description |
        | :--- | :--- |
        | **Build** | v3.1.0-Enhancement |
        | **Database** | Encrypted SQLite |
        | **License** | Enterprise MIT |
        | **Lead Dev** | Ujjwal Tiwari |
        | **GitHub** | [Knight6azer](https://github.com/Knight6azer) |
        """)

    st.divider()
    st.markdown("<div style='text-align:center; color:#64748b; font-size:0.8rem;'>© 2026 BGAI Platforms. Architected for peak performance.</div>", unsafe_allow_html=True)
