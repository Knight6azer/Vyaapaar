# BGAI: Enterprise Predictive Analytics Suite

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.13+-blue.svg)
![Streamlit](https://img.shields.io/badge/streamlit-1.42+-ff4b4b.svg)
![Scikit-Learn](https://img.shields.io/badge/scikit--learn-1.4+-orange.svg)
![Pydantic](https://img.shields.io/badge/pydantic-v2-green.svg)
![Status](https://img.shields.io/badge/status-production-success.svg)
![Version](https://img.shields.io/badge/version-3.1.0-purple.svg)

**BGAI (Business Growth AI)** is a full-stack, Python-native predictive intelligence platform. It bridges the gap between raw business data and actionable strategic foresight using advanced machine learning pipelines, real-time multi-chart visualization, and a secure multi-user backend.

---

## 🚀 System Capabilities

| Module | Features |
|:--|:--|
| **📊 Dashboard** | Premium Glassmorphism UI, Live KPI metrics, activity timeline, interactive health monitoring |
| **📈 Analytics** | Advanced multi-dimensional filters, 4-chart layout (Pie, Area, Bar, Box), Deep Dive JSON inspector |
| **🤖 Predictions** | Scikit-Engine with 4 models, R²/MAE/RMSE metrics, 5-step forecast with 95% Confidence Intervals |
| **📂 CRM** | Portfolio management, regional segmentation, financial record auditing, CSV dataset export |
| **🔌 Integrations** | 8-service marketplace (Slack, Salesforce, etc.), automated demo data generation engines |
| **⚙️ Settings** | Identity management, Credential rotation with strength validation, Global Data Governance |

---

## 🏗️ Architecture & Internal Design

BGAI follows a decoupled, modular architecture designed for enterprise scalability:

- **Frontend (UI Layer)**: Built with Streamlit 1.42+ featuring a custom CSS injection layer for premium "Cyber Dark" aesthetics, responsive layouts, and interactive Plotly visualization.
- **Backend (Logic Layer)**: An optimized Python backend using SQLAlchemy 2.0 ORM for transaction safety and Pydantic v2 for rigorous data validation.
- **ML Layer**: A specialized Scikit-Learn wrapper supporting both linear and non-linear regression models with automated feature engineering and cross-validation.
- **Persistence Layer**: Lightweight yet robust SQLite implementation, easily swappable for PostgreSQL/MySQL via SQLAlchemy.

---

## ⚙️ Configuration & Environment

BGAI utilizes environment variables for secure operation. Create a `.env` file in the root:

| Variable | Description | Default / Requirement |
|:--- | :--- | :--- |
| `BGAI_SECRET_KEY` | Hexadecimal string for JWT signing and session security. | **Required** (Will warn if default is used) |
| `DATABASE_URL` | SQLAlchemy connection string. | `sqlite:///./bgai.db` |
| `BGAI_DEBUG` | Boolean flag for verbose error logging. | `False` |

---

## 🏁 Quick Start

### Installation

```bash
# 1. Clone & Enter
git clone https://github.com/Knight6azer/Business-Insights-Analytic.git
cd Business-Insights-Analytic

# 2. Virtual Env
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 3. Dependencies
pip install -r requirements.txt

# 4. Finalize Setup
cp .env.example .env
streamlit run BGAI.py
```

---

## 📁 Project Structure

```
BGAI/
├── BGAI.py                  # App entry point, global CSS, auth router
├── pages/                   # Unified UI Modules (Dashboard, Analytics, CRM, etc.)
├── backend/
│   ├── auth.py              # JWT + PBKDF2 Secure Auth System
│   ├── crud.py              # High-performance DB Transaction layer
│   ├── ml_engine.py         # Specialized ML Predictive Pipeline
│   ├── models.py            # Data persistence definitions
│   └── schemas.py           # Protocol & Validation schemas
├── CHANGELOG.md             # Version history & roadmap
└── README.md                # System documentation
```

---

## 📜 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

*Architected by Ujjwal Tiwari · [GitHub](https://github.com/Knight6azer/Business-Insights-Analytic)*
