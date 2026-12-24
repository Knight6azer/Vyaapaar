"""
06_Settings.py — BGAI User Settings & Account Management
=========================================================
Profile updates, password rotation, account data export, deletion, and
accurate runtime system information.
"""
import json
import os
import platform
from datetime import datetime, timezone

import streamlit as st

from backend import auth, crud, database, schemas

# ── Auth Guard ──────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.warning("🔒 Please login from the main page.")
    st.stop()

st.title("⚙️ Settings")
st.caption("Manage your profile, password, account data export, and runtime information.")

user = st.session_state["user"]
user_id = user["id"]

tab_p, tab_s, tab_d, tab_a = st.tabs(
    ["👤  Profile", "🔐  Security", "📊  Data Governance", "ℹ️  System Info"]
)

# ── Profile Management ────────────────────────────────────────────────────────
with tab_p:
    st.markdown("### Profile Configuration")
    with st.form("profile_settings_form"):
        col1, col2 = st.columns(2)
        with col1:
            n_name = st.text_input("Display Name", value=user["name"])
            st.text_input("Principal Email", value=user["email"], disabled=True)
        with col2:
            n_comp = st.text_input("Company", value=user.get("company", "") or "")
            st.text_input("System Role", value=user.get("role", "user").upper(), disabled=True)

        if st.form_submit_button("💾 Update Profile", use_container_width=True):
            if not n_name.strip():
                st.error("Display name cannot be blank.")
            else:
                with database.get_db_session() as db_p:
                    upd = crud.update_user(
                        db_p,
                        user_id,
                        schemas.UserUpdate(name=n_name, company=n_comp),
                    )
                if upd:
                    st.session_state["user"]["name"] = upd.name
                    st.session_state["user"]["company"] = upd.company or ""
                    st.success("Profile updated.")
                    st.rerun()
                else:
                    st.error("Account record not found.")

    env_name = os.getenv("BGAI_ENV", "development")
    col_m1, col_m2 = st.columns(2)
    col_m1.metric("Account UID", f"#{user_id}")
    col_m2.metric("Environment", env_name.upper())

# ── Security & Credentials ───────────────────────────────────────────────────
with tab_s:
    st.markdown("### Password Rotation")
    st.caption("Change your account password after verifying your current password.")

    with st.form("security_rotation_form"):
        c_pw = st.text_input("Current Password", type="password")
        n_pw = st.text_input("New Password", type="password")
        v_pw = st.text_input("Confirm New Password", type="password")

        if st.form_submit_button("🔐 Update Password", use_container_width=True):
            if n_pw != v_pw:
                st.error("New password confirmation does not match.")
            elif not c_pw:
                st.error("Enter your current password.")
            else:
                with database.get_db_session() as db_s:
                    db_u = crud.get_user_by_id(db_s, user_id)
                    if db_u and auth.verify_password(c_pw, db_u.password):
                        is_v, msg = auth.validate_password_strength(n_pw)
                        if is_v:
                            crud.change_password(db_s, user_id, n_pw)
                            st.success("Password updated successfully.")
                        else:
                            st.warning(msg)
                    else:
                        st.error("Current password is incorrect.")

    with st.expander("🔒 Password Policy Requirements"):
        st.markdown("""
        1. Minimum length of **8 characters**
        2. At least one **uppercase letter** and one **lowercase letter**
        3. At least one **digit**
        4. At least one **special character** (`!`, `@`, `#`, `$`, etc.)
        """)

# ── Data Governance ──────────────────────────────────────────────────────────
with tab_d:
    st.markdown("### Data Export & Deletion")
    st.caption("Export or remove your business records stored in this instance's database.")

    st.markdown("#### Account Data Export (JSON)")
    with database.get_db_session() as db_d:
        b_data = crud.get_business_data(db_d, user_id)
        p_data = crud.get_predictions(db_d, user_id)
        i_data = crud.get_integrations(db_d, user_id)

        archive = {
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "account": {
                "id": user_id,
                "name": user["name"],
                "email": user["email"],
                "company": user.get("company", ""),
            },
            "business_data": [
                {
                    "id": r.id,
                    "data_type": r.data_type,
                    "description": r.description,
                    "data": r.data,
                    "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                }
                for r in b_data
            ],
            "predictions": [
                {
                    "id": p.id,
                    "name": p.name,
                    "model_type": p.model_type,
                    "status": p.status,
                    "r2_score": p.accuracy_score,
                    "output_data": p.output_data,
                    "created_at": p.created_at.isoformat() if p.created_at else None,
                }
                for p in p_data
            ],
            "integrations_metadata": [
                {
                    "id": i.id,
                    "service": i.service,
                    "is_active": i.is_active,
                    "config": i.config,
                }
                for i in i_data
            ],
        }

    st.download_button(
        "⬇ Download JSON Export",
        data=json.dumps(archive, indent=2),
        file_name=f"BGAI_Archive_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}.json",
        mime="application/json",
        use_container_width=True,
    )

    st.divider()

    st.markdown("#### Danger Zone")
    st.error("Deleting business records cannot be undone.")

    with st.expander("⚠️ Delete All Business Records"):
        st.markdown(
            "This deletes all `business_data` rows belonging to your account "
            "(prediction history and integration metadata are preserved)."
        )
        v_txt = st.text_input("Type 'CONFIRM_PURGE' to authorize", placeholder="CONFIRM_PURGE")
        if st.button("Delete All Business Records", type="primary", use_container_width=True):
            if v_txt == "CONFIRM_PURGE":
                with database.get_db_session() as db_x:
                    cnt = crud.delete_all_user_data(db_x, user_id)
                st.success(f"Deleted {cnt} business data records.")
                st.rerun()
            else:
                st.error("Confirmation text did not match 'CONFIRM_PURGE'.")

# ── System Info Tab ──────────────────────────────────────────────────────────
with tab_a:
    st.markdown("### System Information")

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
            Vyaapaar — Business Growth AI
        </div>
    </div>""", unsafe_allow_html=True)

    db_backend = "SQLite (unencrypted)" if database.SQLALCHEMY_DATABASE_URL.startswith("sqlite") else "External SQLAlchemy DB"
    col_l, col_r = st.columns(2)
    with col_l:
        st.markdown("#### Stack Overview")
        st.markdown(f"""
        | Layer | Implementation |
        | :--- | :--- |
        | **Python** | `{platform.python_version()}` |
        | **UI / API** | Streamlit + FastAPI |
        | **ORM** | SQLAlchemy 2.x |
        | **ML** | scikit-learn |
        | **Auth** | PBKDF2-SHA256 / HS256 JWT |
        """)
    with col_r:
        st.markdown("#### Runtime Details")
        st.markdown(f"""
        | Attribute | Value |
        | :--- | :--- |
        | **Version** | `3.1.0` |
        | **Environment** | `{os.getenv('BGAI_ENV', 'development')}` |
        | **Database** | {db_backend} |
        | **License** | MIT |
        | **Repository** | [Knight6azer/Vyaapaar](https://github.com/Knight6azer/Vyaapaar) |
        """)
