import html
import logging
import platform
import time

import streamlit as st
from pydantic import ValidationError

# Page config MUST be first Streamlit command
st.set_page_config(
    page_title="BGAI — Business Growth AI",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

logger = logging.getLogger("bgai.ui")

try:
    from backend import auth, crud, database, models, schemas
    models.Base.metadata.create_all(bind=database.engine)
except Exception:
    logger.exception("Failed to initialize backend modules or database")
    st.error("Application startup failed. Check server logs and environment configuration.")
    st.stop()

# ─────────────────────────────────────────────
#  GLOBAL CSS — Cyber Dark Theme
# ─────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&display=swap');

:root {
    --bg-main: radial-gradient(ellipse at top left, #1e0a3c 0%, #0f172a 45%, #020617 100%);
    --bg-sidebar: linear-gradient(180deg, #0b0f1e 0%, #0f172a 100%);
    --accent-primary: #8b5cf6;
    --accent-secondary: #6366f1;
    --accent-tertiary: #38bdf8;
    --text-primary: #f1f5f9;
    --text-secondary: #94a3b8;
    --glass-bg: rgba(15, 23, 42, 0.75);
    --glass-border: rgba(139, 92, 246, 0.18);
}

html, body, [class*="css"] { font-family: 'Outfit', sans-serif !important; }

.stApp {
    background: var(--bg-main);
    color: var(--text-primary);
}

[data-testid="stSidebar"] {
    background: var(--bg-sidebar);
    border-right: 1px solid rgba(139, 92, 246, 0.15);
}
[data-testid="stSidebarNav"] a { color: var(--text-secondary) !important; font-weight: 500; }
[data-testid="stSidebarNav"] a:hover { color: #c084fc !important; background: rgba(139, 92, 246, 0.1); }

.stButton>button {
    background: linear-gradient(135deg, var(--accent-primary), var(--accent-secondary));
    color: #fff !important;
    border: none;
    border-radius: 12px;
    padding: 0.6rem 1.6rem;
    font-weight: 700;
    font-size: 0.85rem;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    box-shadow: 0 4px 15px rgba(124, 58, 237, 0.3);
}
.stButton>button:hover {
    box-shadow: 0 0 30px rgba(139, 92, 246, 0.6);
    transform: translateY(-2px);
}
.stButton>button:active { transform: translateY(1px); }

div[data-testid="stExpander"], div[data-testid="stForm"],
div[data-baseweb="card"], .stChatMessage {
    background: var(--glass-bg) !important;
    backdrop-filter: blur(20px);
    border: 1px solid var(--glass-border) !important;
    border-radius: 16px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.5);
}

[data-testid="stMetric"] {
    background: rgba(17, 24, 39, 0.6);
    border: 1px solid rgba(139, 92, 246, 0.15);
    border-radius: 16px;
    padding: 1.2rem;
    backdrop-filter: blur(10px);
}
[data-testid="stMetricLabel"] { color: var(--text-secondary) !important; font-size: 0.85rem; font-weight: 500; }
[data-testid="stMetricValue"] { color: #c084fc !important; font-size: 2.2rem !important; font-weight: 800 !important; }

h1 {
    background: linear-gradient(90deg, #c084fc, #818cf8, #38bdf8);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-weight: 800; letter-spacing: -1.5px;
    margin-bottom: 1.5rem;
}
h2, h3 { color: #e0e7ff !important; font-weight: 700; letter-spacing: -0.5px; }

.stTextInput>div>div>input,
.stNumberInput>div>div>input,
.stDateInput>div>div>input,
.stTextArea textarea {
    background-color: rgba(30, 41, 59, 0.8) !important;
    color: var(--text-primary) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 10px;
}
.stTextInput>div>div>input:focus,
.stNumberInput>div>div>input:focus {
    border-color: var(--accent-primary) !important;
    box-shadow: 0 0 10px rgba(139, 92, 246, 0.2);
}

div[data-baseweb="select"]>div {
    background-color: rgba(30, 41, 59, 0.8) !important;
    color: var(--text-primary) !important;
}

button[data-baseweb="tab"] { color: var(--text-secondary); font-weight: 600; padding: 0.8rem 1.5rem; }
button[data-baseweb="tab"][aria-selected="true"] {
    color: #c084fc !important;
    border-bottom: 3px solid #c084fc !important;
    background: rgba(139, 92, 246, 0.05);
}

.stDataFrame { border-radius: 12px; overflow: hidden; border: 1px solid var(--glass-border); }
hr { border-color: rgba(139, 92, 246, 0.2); }
.stProgress > div > div > div > div { background-image: linear-gradient(90deg, #7c3aed, #38bdf8); }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
#  Session State Bootstrap
# ─────────────────────────────────────────────
for key, default in [
    ("authentication_status", None),
    ("user", None),
]:
    if key not in st.session_state:
        st.session_state[key] = default


# ─────────────────────────────────────────────
#  Login / Register Page
# ─────────────────────────────────────────────
def login_page() -> None:
    st.markdown("""
    <div style="text-align:center; padding: 2.5rem 0 1rem;">
        <div style="font-size:3.2rem; font-weight:800;
                    background:linear-gradient(90deg,#c084fc,#818cf8,#38bdf8);
                    -webkit-background-clip:text; -webkit-text-fill-color:transparent;">
            BGAI
        </div>
        <div style="color:#94a3b8; font-size:1.05rem; margin-top:0.3rem; letter-spacing:1px;">
            Business Growth AI &nbsp;·&nbsp; Predictive Analytics Platform
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div style="display:flex; justify-content:center; gap:0.7rem; flex-wrap:wrap; margin-bottom:2rem;">
        <span style="background:rgba(124,58,237,0.2); color:#c084fc; border:1px solid rgba(124,58,237,0.4);
                     border-radius:20px; padding:0.3rem 0.9rem; font-size:0.8rem;">📊 Analytics</span>
        <span style="background:rgba(79,70,229,0.2); color:#818cf8; border:1px solid rgba(79,70,229,0.4);
                     border-radius:20px; padding:0.3rem 0.9rem; font-size:0.8rem;">🤖 Regression Forecasting</span>
        <span style="background:rgba(56,189,248,0.15); color:#38bdf8; border:1px solid rgba(56,189,248,0.3);
                     border-radius:20px; padding:0.3rem 0.9rem; font-size:0.8rem;">🔌 Demo Marketplace</span>
        <span style="background:rgba(16,185,129,0.15); color:#34d399; border:1px solid rgba(16,185,129,0.3);
                     border-radius:20px; padding:0.3rem 0.9rem; font-size:0.8rem;">🔒 Account Auth</span>
    </div>
    """, unsafe_allow_html=True)

    _, col_mid, _ = st.columns([1, 2, 1])
    with col_mid:
        tab1, tab2 = st.tabs(["🔐  Login", "📝  Register"])

        with tab1:
            with st.form("login_form", clear_on_submit=False):
                email = st.text_input("Email Address", placeholder="you@company.com")
                password = st.text_input("Password", type="password", placeholder="••••••••")
                submit = st.form_submit_button("Login →", use_container_width=True)

            if submit:
                if not email.strip() or not password:
                    st.error("Please enter both email and password.")
                else:
                    try:
                        with database.get_db_session() as db:
                            user = crud.get_user_by_email(db, email)
                            if user and auth.verify_password(password, user.password):
                                crud.update_last_login(db, user.id)
                                st.session_state["authentication_status"] = True
                                st.session_state["user"] = {
                                    "name": user.name,
                                    "email": user.email,
                                    "id": user.id,
                                    "company": user.company or "",
                                    "role": user.role,
                                }
                                st.success(f"Welcome back, {user.name}!")
                                time.sleep(0.3)
                                st.rerun()
                            else:
                                st.error("Incorrect email or password.")
                    except Exception:
                        logger.exception("Login failed unexpectedly")
                        st.error("Unable to complete login right now. Please try again.")

        with tab2:
            with st.form("register_form", clear_on_submit=False):
                col_a, col_b = st.columns(2)
                with col_a:
                    new_name = st.text_input("Full Name", placeholder="Jane Smith")
                    new_email = st.text_input("Email", placeholder="jane@company.com")
                with col_b:
                    company = st.text_input("Company (optional)", placeholder="Acme Corp")
                    new_pw = st.text_input("Password", type="password", placeholder="Min 8 chars")
                confirm_pw = st.text_input("Confirm Password", type="password", placeholder="Repeat password")
                register = st.form_submit_button("Create Account →", use_container_width=True)

            if register:
                if not all([new_name.strip(), new_email.strip(), new_pw, confirm_pw]):
                    st.error("Full name, email, and password fields are required.")
                elif new_pw != confirm_pw:
                    st.error("Passwords do not match.")
                else:
                    valid, msg = auth.validate_password_strength(new_pw)
                    if not valid:
                        st.warning(msg)
                    else:
                        try:
                            user_obj = schemas.UserCreate(
                                email=new_email,
                                password=new_pw,
                                name=new_name,
                                company=company,
                            )
                        except ValidationError as exc:
                            st.error(exc.errors()[0].get("msg", "Invalid registration details."))
                        else:
                            try:
                                with database.get_db_session() as db:
                                    if crud.get_user_by_email(db, user_obj.email):
                                        st.error("An account with this email already exists.")
                                    else:
                                        crud.create_user(db, user_obj)
                                        st.success("Account created! You can now log in.")
                            except Exception:
                                logger.exception("Registration failed unexpectedly")
                                st.error("Unable to create account right now. Please try again.")


# ─────────────────────────────────────────────
#  Home Page (post-login)
# ─────────────────────────────────────────────
def main_app() -> None:
    user = st.session_state["user"]
    safe_name = html.escape(str(user.get("name", "")))
    safe_email = html.escape(str(user.get("email", "")))
    safe_company = html.escape(str(user.get("company", "") or "No company"))
    safe_role = html.escape(str(user.get("role", "user")).upper())

    st.sidebar.markdown(f"""
    <div style="padding:1rem; border-radius:10px; background:rgba(124,58,237,0.12);
                border:1px solid rgba(124,58,237,0.25); margin-bottom:1rem;">
        <div style="font-size:1.1rem; font-weight:700; color:#c084fc;">👤 {safe_name}</div>
        <div style="font-size:0.75rem; color:#94a3b8; margin-top:0.3rem;">{safe_email}</div>
        <div style="font-size:0.75rem; color:#94a3b8;">{safe_company}</div>
        <div style="margin-top:0.5rem;">
            <span style="background:rgba(16,185,129,0.15); color:#34d399;
                         border-radius:12px; padding:0.15rem 0.6rem; font-size:0.75rem;">
                ● {safe_role}
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if st.sidebar.button("🚪  Logout", use_container_width=True):
        st.session_state["authentication_status"] = None
        st.session_state["user"] = None
        st.rerun()

    st.title("BGAI — Business Growth AI")
    st.markdown(
        "Navigate using the **sidebar** to access any module. "
        "Use **Integrations → Data Simulation** to create clearly labelled synthetic demo data."
    )

    st.divider()

    with database.get_db_session() as db:
        stats = crud.get_user_stats(db, user["id"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📊 Total Predictions", stats["total_predictions"])
    c2.metric("📂 Data Records", stats["total_data_records"])
    c3.metric("🔌 Saved Integrations", stats["active_integrations"])
    avg_r2 = stats.get("avg_r2_score")
    c4.metric("🎯 Avg Holdout R²", f"{avg_r2:.3f}" if avg_r2 is not None else "—")

    st.divider()

    st.markdown("### 🏗️ Platform Modules")
    r1c1, r1c2 = st.columns(2)

    with r1c1:
        st.markdown("""
        <div style="background:rgba(124,58,237,0.08); border:1px solid rgba(124,58,237,0.2);
                    border-radius:12px; padding:1.2rem; height:100%;">
            <div style="font-size:1.5rem;">📊</div>
            <div style="font-weight:700; color:#c084fc; margin:0.4rem 0;">Analytics</div>
            <div style="color:#94a3b8; font-size:0.88rem;">
                Interactive Plotly charts (pie, area, bar, box) with date-range and category
                filters, summary statistics, and CSV export.
            </div>
        </div>""", unsafe_allow_html=True)

    with r1c2:
        st.markdown("""
        <div style="background:rgba(79,70,229,0.08); border:1px solid rgba(79,70,229,0.2);
                    border-radius:12px; padding:1.2rem; height:100%;">
            <div style="font-size:1.5rem;">🤖</div>
            <div style="font-weight:700; color:#818cf8; margin:0.4rem 0;">ML Predictions</div>
            <div style="color:#94a3b8; font-size:0.88rem;">
                Linear, Polynomial (Ridge), Random Forest &amp; Gradient Boosting regressors
                with explicit target selection, chronological holdout metrics, and naïve baselines.
            </div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    r2c1, r2c2 = st.columns(2)

    with r2c1:
        st.markdown("""
        <div style="background:rgba(56,189,248,0.07); border:1px solid rgba(56,189,248,0.2);
                    border-radius:12px; padding:1.2rem; height:100%;">
            <div style="font-size:1.5rem;">📂</div>
            <div style="font-weight:700; color:#38bdf8; margin:0.4rem 0;">CRM &amp; Data Layer</div>
            <div style="color:#94a3b8; font-size:0.88rem;">
                SQLAlchemy ORM persistence with SQLite default (configurable via DATABASE_URL),
                manual record entry, per-record deletion, and CSV export.
            </div>
        </div>""", unsafe_allow_html=True)

    with r2c2:
        st.markdown("""
        <div style="background:rgba(16,185,129,0.07); border:1px solid rgba(16,185,129,0.2);
                    border-radius:12px; padding:1.2rem; height:100%;">
            <div style="font-size:1.5rem;">🔒</div>
            <div style="font-weight:700; color:#34d399; margin:0.4rem 0;">Security &amp; Auth</div>
            <div style="color:#94a3b8; font-size:0.88rem;">
                PBKDF2-SHA256 password hashing, centralized password strength checks,
                account-scoped CRUD queries, and JWT utilities for the separate FastAPI service.
            </div>
        </div>""", unsafe_allow_html=True)

    st.divider()
    st.markdown(
        f"<div style='text-align:center; color:#64748b; font-size:0.78rem;'>"
        f"BGAI v3.1.0 · Python {html.escape(platform.python_version())} · Streamlit · "
        f"SQLAlchemy · scikit-learn · Maintainer: Ujjwal Tiwari</div>",
        unsafe_allow_html=True,
    )


if st.session_state["authentication_status"]:
    main_app()
else:
    login_page()
