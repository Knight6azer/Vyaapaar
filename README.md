# Vyaapaar — BGAI: Business Growth AI

**A Python-native business intelligence and predictive analytics application for organizing account-scoped business records, exploring trends, and running evaluated regression forecasts through a Streamlit UI and standalone FastAPI service.**

> **Product identity:** The repository is named **Vyaapaar**. The application code and interface identify the product as **BGAI (Business Growth AI)**. This README preserves that identity while pointing to the repository at [Knight6azer/Vyaapaar](https://github.com/Knight6azer/Vyaapaar).

## Problem

Small teams and business operators often store operational and financial records across disconnected spreadsheets and ad-hoc notes. That fragmentation makes it harder to inspect trends, compare categories or regions, maintain a consistent record history, and experiment with transparent forecasts.

## Why it matters

Vyaapaar / BGAI brings business-record management, interactive visualization, and evaluated univariate regression workflows into a single Python workspace:

- Store and filter business records scoped to each user account.
- Inspect distributions, timelines, and regional totals with Plotly charts.
- Evaluate regression models with chronological holdout splits and a naïve baseline rather than misleading in-sample scores.
- Review saved prediction runs and export account data as CSV or JSON.

**Scope note:** This repository demonstrates local workflows and automated verification on synthetic fixtures. It does not establish suitability for regulated, high-volume, or mission-critical production deployments without external security review, database migrations, real benchmarks, and infrastructure hardening.

## Architecture

### Streamlit application path

The Streamlit UI imports backend Python modules directly; it does not call FastAPI as an intermediary.

```text
Manual Entry / CSV Upload / Synthetic Demo Data
                    |
                    v
          Streamlit User Interface
          (BGAI.py and pages/)
                    |
          +---------+----------+
          |                    |
          v                    v
   backend/crud.py      backend/ml_engine.py
   backend/auth.py      (scikit-learn pipelines)
          |                    |
          v                    v
     SQLAlchemy 2.x     Chronological holdout metrics,
          |             baseline & heuristic bands
          v
  SQLite (default site.db) or DATABASE_URL
```

### Standalone FastAPI surface

```text
API Client
   |
   v
FastAPI (backend/main.py)
   |  GET  /health, /stats, /business-data, /predictions, /integrations
   |  POST /register, /token, /business-data, /predictions, /feedback, /integrations
   |  PATCH /integrations/{id}/toggle
   |  DELETE /business-data/{id}, /predictions/{id}
   v
backend/auth.py -> backend/crud.py -> SQLAlchemy -> SQLite / DATABASE_URL
```

### Components

| Component | Responsibility |
| :--- | :--- |
| `BGAI.py` | Streamlit entry point, login/register flow, session-safe DB usage, global theme, escaped user display, home KPIs |
| `pages/01_Dashboard.py` | Account KPIs, `Avg Holdout R²`, activity charts, recent records, and live `SELECT 1` DB check |
| `pages/02_Analytics.py` | Date/type filters, empty-filter handling, 4 Plotly charts, summary table, JSON inspector, CSV export |
| `pages/03_Predictions.py` | Explicit target-column selector, CSV/JSON/demo input, chronological holdout metrics, naïve baseline, heuristic band chart, prediction history |
| `pages/04_CRM.py` | Account-scoped record inventory, filters, safe value parsing, manual entry, single-record deletion, CSV export |
| `pages/05_Integrations.py` | Local integration **metadata** management (clearly labelled simulated/non-live) and synthetic demo data generators |
| `pages/06_Settings.py` | Profile updates, password rotation, JSON account archive export, confirmed `business_data` purge, truthful runtime info |
| `backend/auth.py` | PBKDF2-SHA256 hashing, centralized password strength policy, HS256 JWT utilities, fail-closed `BGAI_SECRET_KEY` check in staging/production |
| `backend/database.py` | `DATABASE_URL` support (defaulting to root `site.db`), SQLite `PRAGMA foreign_keys=ON`, rollback-safe `get_db()` and `get_db_session()` |
| `backend/models.py` | SQLAlchemy ORM tables (`users`, `business_data`, `predictions`, `feedback`, `integrations`) with indexed foreign keys and UTC timestamps |
| `backend/schemas.py` | Pydantic v2 DTOs with email normalization, blank-string rejection, feedback type literals, and immutable role updates |
| `backend/crud.py` | Account-scoped CRUD helpers with rollback on `SQLAlchemyError` and SQL-side KPI aggregation |
| `backend/ml_engine.py` | Validation, explicit target selection, chronological holdout, `TimeSeriesSplit` CV, naïve persistence baseline, 4 scikit-learn pipelines, reproducibility metadata |
| `backend/main.py` | Standalone FastAPI service with env-driven CORS allowlist, 2 MB request-size cap, safe error handler, and account-scoped endpoints |

### Persistence and encryption

- `backend/database.py` reads `DATABASE_URL` from the environment and falls back to `sqlite:///<repo-root>/site.db` for backward compatibility with existing local databases.
- **SQLite is not encrypted by this implementation.** Use OS/disk encryption or an encrypted database backend if at-rest encryption is required.
- Always back up `site.db` (or your configured database) before schema changes. For SQLite: copy the file while the app is stopped or use `sqlite3 site.db ".backup backup.db"`.

## Dataset

No real-world benchmark dataset is committed in this repository. Supported inputs are:

- **User-uploaded CSV** (`pages/03_Predictions.py`, max 2 MB): converted to `{"values": [...]}`; user explicitly selects the numeric target column.
- **Manual JSON payload** (`pages/03_Predictions.py` and `POST /predictions`): expects `{"values": [{...}, ...], "target_column": "<col>"}` with at least 5 observations.
- **Manual business records** (`pages/04_CRM.py`): stored in `business_data` with `data_type`, `region`, `value`, `date`, and `notes`.
- **Synthetic demo data**:
  - Predictions page built-in demo: 12 observations (`month` 1..12, `value = 1000 + 150*month + 10*month²`), explicitly targeting `value`.
  - Integrations page generator: creates 15 synthetic records flagged `"synthetic": true` or 5 demo prediction runs (12 observations targeting `y`).

### Target-selection rules

1. If `target_col` or `input_data["target_column"]` is supplied, it must exist, must not be `_idx`, and must be numeric.
2. Otherwise, the engine checks preferred target names (`value`, `target`, `y`, `sales`, `revenue`) among numeric columns.
3. Otherwise, if exactly one non-`_idx` numeric column exists, it is selected.
4. If multiple numeric columns exist without an explicit target or preferred name, the engine rejects the request with a clear error listing available columns.

All target values are validated to be finite numbers (no `NaN`, `null`, or `±inf`).

## Approach

### Validation and preprocessing

- **Minimum observations:** 5 rows (rejects smaller inputs instead of reporting in-sample training scores).
- **Maximum input cap:** 10,000 rows per prediction request.
- **Split strategy:** Chronological holdout (`shuffle=False`), holding out the final 20% (minimum 2 test rows, minimum 3 train rows) so future observations never leak into training.
- **Cross-validation:** `TimeSeriesSplit` CV R² is computed when at least 10 observations are present.
- **Leakage prevention:** `StandardScaler` and `PolynomialFeatures` live inside `sklearn.pipeline.Pipeline` and are fit strictly on training folds.
- **Naïve baseline:** Compares model holdout MAE/RMSE/R² against a last-observed-value persistence baseline.
- **Forecasting:** Refits the validated pipeline on the full ordered series to forecast 5 steps ahead (`_idx + 1`..`+ 5`).

### Models

| Model name | Pipeline | Key parameters |
| :--- | :--- | :--- |
| `Linear Regression` | `StandardScaler -> LinearRegression` | Defaults |
| `Polynomial Regression` | `PolynomialFeatures(degree=2) -> StandardScaler -> Ridge` | `alpha=1.0` |
| `Random Forest` | `StandardScaler -> RandomForestRegressor` | `n_estimators=200, max_depth=6, random_state=42, n_jobs=1` |
| `Gradient Boosting` | `StandardScaler -> GradientBoostingRegressor` | `n_estimators=150, learning_rate=0.1, max_depth=4, random_state=42` |

Unrecognized model names raise a validation error instead of silently falling back to Linear Regression.

### Uncertainty and metrics

- **R² (`r2_score`)** is reported honestly, including negative values (negative R² means the model underperforms predicting the test mean).
- **No fabricated confidence:** `confidence` is `None`; the UI displays `Holdout R²`, `MAE`, `RMSE`, and `Naïve Baseline MAE`.
- **Uncertainty band:** `±1.96 × residual_std` (sample std of holdout residuals). This is explicitly labelled as a **heuristic residual-std band — not a calibrated 95% statistical prediction interval**.
- **Classification metrics** (precision, recall, F1) are not applicable to this regression-only model set.

## Results

### Real-world benchmarks

**No real-world benchmark results are published in this repository.**

### Reproducible synthetic demo check

Measured on Windows, Python 3.13.11, `scikit-learn 1.7.2`, using the built-in 12-observation **synthetic quadratic** demo (`value = 1000 + 150*month + 10*month²`, `target_column="value"`, chronological holdout: 10 train / 2 test, `random_seed=42`):

| Model | Holdout R² | MAE | RMSE | TimeSeriesSplit CV R² | Naïve Baseline MAE | Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Linear Regression` | -1.2715 | 280.00 | 286.36 | -0.2588 | 550.00 | 10.32 |
| `Polynomial Regression` | 0.9905 | 17.14 | 18.51 | 0.9340 | 550.00 | 11.53 |
| `Random Forest` | -14.4080 | 721.20 | 745.81 | -13.4477 | 550.00 | 750.33 |
| `Gradient Boosting` | -8.3795 | 550.00 | 581.89 | -8.2515 | 550.00 | 240.32 |

*Interpretation note:* These numbers reflect a tiny, noise-free synthetic quadratic curve and must **not** be generalized to real business data. `Polynomial Regression` scores highest here only because the synthetic generator is degree-2 polynomial. Tree ensembles (`Random Forest`, `Gradient Boosting`) cannot extrapolate monotonic trends beyond the training domain, which is directly exposed by the chronological holdout split.

### Automated test suite

Command executed:

```bash
python -m compileall -q BGAI.py pages backend tests
python -m unittest discover -s tests -v
```

Result on Python 3.13.11 (local Windows environment): **PASS — 37/37 tests passed in 5.210s** (`test_auth.py`, `test_crud.py`, `test_ml_engine.py`, `test_api.py`, `test_streamlit_smoke.py`).

## Error Analysis

| Severity | Finding from baseline audit | Status | Resolution / Remaining note |
| :--- | :--- | :--- | :--- |
| High | Hardcoded fallback JWT secret in `backend/auth.py` | **Fixed** | Fails closed (`RuntimeError`) when `BGAI_ENV` is `staging`/`production`/`prod` and `BGAI_SECRET_KEY` is missing, placeholder, or `<32` chars; dev/test uses ephemeral CSPRNG key |
| High | ML engine selected first numeric column after `_idx` (could target `month`) | **Fixed** | Explicit `target_col`/`target_column` support, preferred names (`value`, `target`, `y`, `sales`, `revenue`), rejects `_idx` and ambiguous multi-column inputs |
| High | In-sample evaluation for small sets, random split, ordinary CV, fake confidence, mislabelled 95% CI | **Fixed** | Enforces ≥5 observations, chronological holdout (`shuffle=False`), `TimeSeriesSplit` CV (≥10 rows), naïve baseline, `confidence=None`, heuristic band label |
| High | `.devcontainer/devcontainer.json` disabled CORS and XSRF protection | **Fixed** | Removed `--server.enableCORS false --server.enableXsrfProtection false` |
| High | `pages/06_Settings.py` called `datetime.now()` without importing `datetime` | **Fixed** | Imported `datetime` and `timezone`; verified by AST smoke test |
| Medium | `DATABASE_URL` documented but ignored by `backend/database.py` | **Fixed** | Reads `DATABASE_URL`, defaults to `site.db`, enables SQLite `PRAGMA foreign_keys=ON`, adds rollback handling |
| Medium | User-controlled values interpolated into HTML-enabled Markdown | **Fixed** | Escaped with `html.escape()` in `BGAI.py`, `01_Dashboard.py`, `05_Integrations.py` |
| Medium | Marketplace simulated rows looked like live OAuth connections | **Fixed** | Explicitly labelled as metadata-only / simulated; no live provider OAuth/API sync exists |
| Medium | Settings System Info falsely claimed `"Encrypted SQLite"` | **Fixed** | Updated to `"SQLite (unencrypted)"` and real runtime `platform.python_version()` / `BGAI_ENV` |
| Medium | Missing automated tests and CI workflow | **Fixed** | Added 37 `unittest`/FastAPI/AppTest checks and `.github/workflows/ci.yml` |
| Low | No rate limiting on `/token` or `/register` | **Open** | Add reverse-proxy or middleware rate limiting before public exposure |
| Low | No schema migration tool (Alembic) | **Open** | Currently uses `Base.metadata.create_all()`; add Alembic before changing columns on live databases |
| Low | Multivariate / calendar-aware forecasting not yet supported | **Open** | Current ML engine uses row order (`_idx`) as its only feature |

## Tech Stack

Verified against `requirements.txt` and runtime environment (Python 3.13.11 locally; Python 3.11 in dev container and CI matrix 3.11/3.13):

| Layer | Technology |
| :--- | :--- |
| Language | Python 3.10+ (`3.11` in dev container, `3.13.11` tested locally) |
| UI | Streamlit (`>=1.42.0`, tested `1.51.0`) |
| API | FastAPI (`>=0.111.0`, tested `0.115.6`), Uvicorn (`>=0.29.0`, tested `0.41.0`) |
| ORM / DB | SQLAlchemy 2.x (`>=2.0.30`, tested `2.0.46`), SQLite (unencrypted default) |
| Validation | Pydantic v2 (`>=2.6.0`, tested `2.12.5`), `email-validator` |
| Auth utilities | Passlib (`pbkdf2_sha256`), `bcrypt`, `python-jose[cryptography]` |
| ML & Data | scikit-learn (`>=1.4.0`, tested `1.7.2`), pandas (`2.3.3`), NumPy (`2.2.6`) |
| Visualization | Plotly (`6.5.2`), Matplotlib (`3.10.6`) |
| Configuration | `python-dotenv` |
| Testing & CI | Python `unittest`, FastAPI `TestClient`, Streamlit `AppTest`, GitHub Actions (`pytest`, `ruff`, `pip-audit`) |

## Demo

All demo capabilities run **locally** using synthetic data:

- 12-observation synthetic monthly series on the **Predictions** page.
- CSV upload (max 2 MB) and manual JSON prediction entry with explicit target selection.
- 15 synthetic business records and 5 demo prediction generators on the **Integrations** page.
- **No live public deployment URL** and **no live third-party OAuth/API integrations** are configured in this repository.

## Installation

### Prerequisites

- Python 3.10+ (3.11 or 3.13 recommended)
- Git

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/Knight6azer/Vyaapaar.git
cd Vyaapaar

python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and generate a strong secret:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Key variables:

| Variable | Description | Default |
| :--- | :--- | :--- |
| `BGAI_ENV` | `development`, `staging`, or `production` | `development` |
| `BGAI_SECRET_KEY` | HS256 JWT signing key (**required, ≥32 chars** in `staging`/`production`) | Ephemeral random key in dev |
| `DATABASE_URL` | SQLAlchemy connection string | `sqlite:///./site.db` |
| `BGAI_CORS_ORIGINS` | Comma-separated allowed origins for FastAPI | `http://localhost:3000,http://127.0.0.1:3000` |

Never commit `.env`, `site.db`, or real credentials.

### 3. Run the Streamlit application

```bash
streamlit run BGAI.py
```

Open the local URL printed by Streamlit (typically `http://localhost:8501`).

### 4. Run the standalone FastAPI service (optional)

```bash
uvicorn backend.main:app --reload
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

### 5. Run the test suite

```bash
python -m compileall -q BGAI.py pages backend tests
python -m unittest discover -s tests -v
```

If `pytest` and `ruff` are installed:

```bash
ruff check BGAI.py pages backend tests
pytest
```

## Screenshots

No product screenshots are committed in this repository yet. Suggested captures from a local run:

1. Login and registration view.
2. Dashboard with synthetic demo records and live DB health check.
3. Analytics filters, 4-chart grid, and JSON inspector.
4. Predictions explicit target selector, chronological holdout metrics, baseline comparison, and forecast band.
5. CRM inventory, manual entry, and CSV export.
6. Settings profile, export, and system info.

## Future Improvements

### P1 — Reliability & Security

- Add rate limiting for `/token` and `/register` (e.g., via reverse proxy or slowapi).
- Add Alembic database migrations before introducing breaking schema changes.
- Run `pip-audit` and `ruff` in CI with strict advisory triage and pin exact tested versions in a lockfile.
- Add automated browser/E2E tests (e.g., Playwright) covering login, page navigation, and mobile/tablet/desktop accessibility.
- Add optional real OAuth/API connectors only where credentials, scopes, secret storage, and webhook verification are implemented and tested.

### P2 — Modeling & Product Maturity

- Support multivariate features and date-aware lags/seasonality rather than row-index-only regression.
- Add calibrated prediction intervals (e.g., conformal prediction on rolling residuals).
- Add a fixed, licensed public benchmark dataset with committed reproducible evaluation reports.
- Add query pagination and server-side filtering for large business-record datasets.
- Add structured JSON logging, deployment manifests, privacy notice/retention policy, and monitoring.

## Project History

Consolidated from the former `CHANGELOG.md` (removed after confirming all unique entries are preserved here):

- **3.1.0 (audited & hardened):**
  - Security: fail-closed `BGAI_SECRET_KEY` policy in staging/production (ephemeral key in dev), removed dev-container CORS/XSRF disable flags, `html.escape()` on interpolated user fields, centralized password strength policy (including lowercase) across UI and API, env-driven FastAPI CORS allowlist, 2 MB request-size cap.
  - Database & API: honoured `DATABASE_URL` with `site.db` fallback, SQLite foreign keys enabled, rollback-safe sessions (`get_db` / `get_db_session`), indexed foreign keys, UTC timestamps, added `/health`, `/stats`, `DELETE /business-data/{id}`, `DELETE /predictions/{id}`, and `PATCH /integrations/{id}/toggle`.
  - ML Engine: explicit `target_column` selection, strict finite/null/duplicate/row-cap validation, chronological holdout split, `TimeSeriesSplit` CV, naïve last-observed-value baseline, negative R² preservation, `confidence=None`, heuristic uncertainty band label, reproducibility metadata.
  - UI & Docs: fixed `datetime` import in `06_Settings.py`, empty-filter handling in `02_Analytics.py` and `04_CRM.py`, truthful metadata-only labels in `05_Integrations.py`, removed false `"Encrypted SQLite"` claim, added 37 automated tests and GitHub Actions CI, consolidated docs into `README.md`.
- **3.1.0 — March 2026 (initial release):** UI glassmorphism overhaul, dashboard health cards, analytics JSON inspector, CRM deletion audit, password validation feedback, SQL-aggregated `get_user_stats`, unified Plotly theme, improved error handling.
- **3.0.0 — March 2026:** Polynomial Regression and Gradient Boosting models, R²/MAE/RMSE metrics, 5-fold CV, 5-step forecasts, dashboard KPIs/charts, analytics filters/box plot/regional bar/CSV export, prediction history, CRM filters/export/delete, 8-service marketplace catalog and demo generators, settings profile/password/JSON export/purge, `BGAI_SECRET_KEY` via `.env`, `last_login`, Pydantic v2 schemas, `accuracy_score` and `description` columns, removed hardcoded secret from `auth.py` (warning fallback later removed in audit).
- **2.5.0 — February 2026:** Glassmorphism CSS theme, Plotly integration, initial Random Forest and Linear Regression models, CRM form with JSON storage, integration management, static settings page, tabbed navigation.
- **2.0.0 — January 2026:** Modular Streamlit pages, FastAPI backend, SQLAlchemy ORM entities, Pydantic v1 schemas, Passlib PBKDF2-SHA256 hashing.
- **1.0.0 — December 2025:** Initial single-file Streamlit prototype with basic login/register, static demo data, and single linear regression model.

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).

---

**Maintainer:** Ujjwal Tiwari · [GitHub](https://github.com/Knight6azer)  
**Repository:** [Knight6azer/Vyaapaar](https://github.com/Knight6azer/Vyaapaar)
