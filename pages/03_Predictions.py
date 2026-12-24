"""
03_Predictions.py — BGAI ML Predictions Interface
=================================================
Explicit target selection, chronological holdout evaluation, naïve baseline
comparison, and heuristic uncertainty bands.
"""
import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from backend import crud, database, ml_engine, schemas

MAX_CSV_BYTES = 2 * 1024 * 1024  # 2 MB

# ── Auth Guard ──────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.warning("🔒 Please login from the main page.")
    st.stop()

st.title("🤖 Predictions")
st.caption(
    "Train univariate regression models on ordered datasets with chronological "
    "holdout evaluation and naïve persistence baseline comparison."
)

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font_color="#cbd5e1",
    xaxis=dict(showgrid=False),
    yaxis=dict(gridcolor="rgba(255,255,255,0.07)"),
    margin=dict(t=40, b=20, l=10, r=10),
)

tab1, tab2 = st.tabs(["🚀  New Prediction", "📋  Prediction History"])

# ── Training Tab ──────────────────────────────────────────────────────────────
with tab1:
    st.markdown("### 1. Model Configuration")

    MODEL_INFO = {
        "Linear Regression": {
            "icon": "📏",
            "desc": "Fits a linear trend over row order. Fast and interpretable.",
            "color": "#818cf8",
        },
        "Polynomial Regression": {
            "icon": "〰️",
            "desc": "Degree-2 polynomial features with Ridge regularization.",
            "color": "#c084fc",
        },
        "Random Forest": {
            "icon": "🌲",
            "desc": "200-tree ensemble. Note: trees do not extrapolate trend well.",
            "color": "#34d399",
        },
        "Gradient Boosting": {
            "icon": "⚡",
            "desc": "Sequential boosted trees (150 estimators, depth 4).",
            "color": "#f59e0b",
        },
    }

    model_cols = st.columns(len(MODEL_INFO))
    current_model = st.session_state.get("selected_model", "Linear Regression")

    for idx, (name, info) in enumerate(MODEL_INFO.items()):
        with model_cols[idx]:
            selected = current_model == name
            border = info["color"] if selected else "rgba(139, 92, 246, 0.1)"
            bg = "rgba(139, 92, 246, 0.15)" if selected else "rgba(15, 23, 42, 0.4)"
            st.markdown(f"""
            <div style="border:1.5px solid {border}; background:{bg};
                        border-radius:14px; padding:1rem; text-align:center;
                        min-height:130px; backdrop-filter:blur(8px);">
                <div style="font-size:1.8rem; margin-bottom:0.4rem;">{info['icon']}</div>
                <div style="font-weight:700; color:{info['color'] if selected else '#94a3b8'}; font-size:0.9rem;">{name}</div>
                <div style="color:#94a3b8; font-size:0.75rem; margin-top:0.4rem; line-height:1.2;">{info['desc']}</div>
            </div>""", unsafe_allow_html=True)

    selected_model = st.selectbox(
        "Select Model",
        list(MODEL_INFO.keys()),
        index=list(MODEL_INFO.keys()).index(current_model),
        help="Choose a regression algorithm to evaluate and forecast.",
    )
    st.session_state["selected_model"] = selected_model

    st.divider()
    st.markdown("### 2. Dataset Input & Target Column")

    c1, c2 = st.columns([2, 1])
    with c1:
        pred_name = st.text_input(
            "Prediction Title",
            "Strategic Growth Forecast",
            help="Label used to identify this run in your history.",
        )
    with c2:
        input_method = st.selectbox(
            "Data Source",
            ["Use System Demo (Synthetic)", "Upload CSV", "Manual JSON Entry"],
        )

    input_data = None
    target_column = None

    if input_method == "Upload CSV":
        file = st.file_uploader("Upload ordered dataset (CSV, max 2 MB)", type="csv")
        if file is not None:
            if file.size > MAX_CSV_BYTES:
                st.error("CSV file exceeds the 2 MB limit.")
            else:
                try:
                    csv_df = pd.read_csv(file)
                    if csv_df.empty:
                        st.error("Uploaded CSV contains no rows.")
                    else:
                        st.dataframe(csv_df.head(5), use_container_width=True)
                        records = csv_df.to_dict(orient="records")
                        num_cols = ml_engine.list_numeric_columns(records)
                        if not num_cols:
                            st.error("No numeric columns found in the uploaded CSV.")
                        else:
                            default_idx = num_cols.index("value") if "value" in num_cols else 0
                            target_column = st.selectbox(
                                "Target Column to Forecast",
                                options=num_cols,
                                index=default_idx,
                                help="Explicitly choose which numeric column the model predicts.",
                            )
                            input_data = {"values": records, "target_column": target_column}
                except Exception as exc:
                    st.error(f"Could not parse CSV file: {exc}")
    elif input_method == "Manual JSON Entry":
        default_json = json.dumps(
            {"values": [{"month": i, "value": 1000 + i * 150} for i in range(1, 9)]},
            indent=2,
        )
        json_str = st.text_area("JSON Payload (at least 5 rows)", default_json, height=180)
        try:
            parsed = json.loads(json_str)
            if isinstance(parsed, dict) and isinstance(parsed.get("values"), list):
                num_cols = ml_engine.list_numeric_columns(parsed["values"])
                if num_cols:
                    default_idx = (
                        num_cols.index("value") if "value" in num_cols
                        else (num_cols.index("y") if "y" in num_cols else 0)
                    )
                    target_column = st.selectbox(
                        "Target Column to Forecast",
                        options=num_cols,
                        index=default_idx,
                    )
                    parsed["target_column"] = target_column
                input_data = parsed
            else:
                st.error("JSON must be an object with a 'values' list.")
        except json.JSONDecodeError as exc:
            st.error(f"Invalid JSON format: {exc.msg}")
    else:
        demo_values = [
            {"month": i, "value": 1000 + (i * 150) + (i ** 2 * 10)}
            for i in range(1, 13)
        ]
        target_column = "value"
        input_data = {"values": demo_values, "target_column": target_column}
        st.info(
            "Using a 12-observation **synthetic** monthly demo dataset "
            "(target column explicitly set to `value`)."
        )

    st.divider()
    if st.button("🚀 Run Evaluation & Forecast", use_container_width=True):
        if not input_data:
            st.warning("Valid dataset input is required.")
        else:
            with st.spinner("Evaluating chronological holdout and generating forecast..."):
                result = ml_engine.train_and_predict(
                    selected_model, input_data, target_col=target_column
                )

            if "error" in result:
                st.error(f"Execution Failed: {result['error']}")
            else:
                st.success(f"Completed run: {pred_name} (target: `{result['target_column']}`)")

                metrics = result.get("metrics", {})
                m1, m2, m3, m4 = st.columns(4)
                r2 = metrics.get("r2_score")
                m1.metric("Holdout R²", f"{r2:.3f}" if r2 is not None else "N/A")
                m2.metric("MAE", f"{metrics.get('mae', 0):.2f}" if metrics.get("mae") is not None else "N/A")
                m3.metric("RMSE", f"{metrics.get('rmse', 0):.2f}" if metrics.get("rmse") is not None else "N/A")
                base_mae = metrics.get("baseline_mae")
                m4.metric(
                    "Naïve Baseline MAE",
                    f"{base_mae:.2f}" if base_mae is not None else "N/A",
                    help="MAE of always predicting the last observed training value.",
                )

                cv_r2 = metrics.get("cv_r2_mean")
                st.caption(
                    f"Split: `{result.get('split_method')}` "
                    f"({result.get('training_samples')} train / {result.get('test_samples')} test) · "
                    f"TimeSeriesSplit CV R²: {f'{cv_r2:.3f}' if cv_r2 is not None else 'N/A (requires ≥10 rows)'} · "
                    f"Latency: {result.get('inference_latency_ms')} ms"
                )

                forecast = result.get("forecast", [])
                if forecast:
                    df_fc = pd.DataFrame(forecast)
                    fig = go.Figure()
                    fig.add_trace(
                        go.Scatter(
                            x=df_fc["step"],
                            y=df_fc["upper"],
                            mode="lines",
                            line=dict(width=0),
                            showlegend=False,
                        )
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=df_fc["step"],
                            y=df_fc["lower"],
                            mode="lines",
                            fill="tonexty",
                            fillcolor="rgba(139, 92, 246, 0.15)",
                            line=dict(width=0),
                            name="Heuristic band (±1.96σ residual std)",
                        )
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=df_fc["step"],
                            y=df_fc["value"],
                            mode="lines+markers",
                            line=dict(color="#8b5cf6", width=3),
                            marker=dict(size=8),
                            name="Forecast",
                        )
                    )
                    fig.update_layout(
                        **PLOTLY_LAYOUT,
                        title="5-Step Forecast (Heuristic Uncertainty Band — Not a Calibrated 95% PI)",
                        xaxis_title="Steps Ahead",
                        yaxis_title=result["target_column"],
                    )
                    st.plotly_chart(fig, use_container_width=True)

                with database.get_db_session() as db:
                    crud.create_prediction(
                        db,
                        schemas.PredictionCreate(
                            name=pred_name,
                            model_type=selected_model,
                            input_data=input_data,
                            target_column=target_column,
                        ),
                        result,
                        st.session_state["user"]["id"],
                    )
                st.toast("Prediction saved to history.")

# ── History Tab ──────────────────────────────────────────────────────────────
with tab2:
    st.markdown("### 📋 Archive & Results")
    with database.get_db_session() as db:
        history = crud.get_predictions(db, st.session_state["user"]["id"])

    if not history:
        st.info("No historical runs found. Run a new prediction in the first tab.")
    else:
        for item in history:
            status_icon = "🔵" if item.status == "completed" else "⚪"
            with st.expander(
                f"{status_icon} {item.name or 'Unnamed'} — {item.model_type} "
                f"({item.created_at.strftime('%Y-%m-%d')})"
            ):
                c1, c2, c3 = st.columns(3)
                c1.metric(
                    "Holdout R²",
                    f"{item.accuracy_score:.3f}" if item.accuracy_score is not None else "N/A",
                )
                mae = (
                    (item.output_data or {}).get("metrics", {}).get("mae")
                    if isinstance(item.output_data, dict)
                    else None
                )
                c2.metric("MAE", f"{mae:.2f}" if mae is not None else "N/A")
                c3.metric("Status", item.status.upper())

                if isinstance(item.output_data, dict) and "forecast" in item.output_data:
                    h_df = pd.DataFrame(item.output_data["forecast"])
                    fig_h = px.line(h_df, x="step", y="value", color_discrete_sequence=["#a78bfa"])
                    fig_h.update_layout(**PLOTLY_LAYOUT, height=250)
                    st.plotly_chart(fig_h, use_container_width=True)

                if st.button("Delete Record", key=f"del_{item.id}"):
                    with database.get_db_session() as db_del:
                        crud.delete_prediction(db_del, item.id, st.session_state["user"]["id"])
                    st.rerun()
