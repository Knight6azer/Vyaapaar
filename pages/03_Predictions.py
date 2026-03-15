"""
03_Predictions.py — BGAI ML Predictions Interface
=================================================
Enables users to train machine learning models and generate
probabilistic forecasts with confidence intervals.
"""
import io
import json
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from backend import database, crud, ml_engine, schemas

# ── Auth Guard ──────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.warning("🔒 Please login from the main page.")
    st.stop()

st.title("🤖 Predictions")
st.caption("Train specialized ML models on your datasets and generate strategic forecasts.")

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font_color="#cbd5e1",
    xaxis=dict(showgrid=False),
    yaxis=dict(gridcolor="rgba(255,255,255,0.07)"),
    margin=dict(t=40, b=20, l=10, r=10),
)

tab1, tab2 = st.tabs(["🚀  New Prediction", "📋  Prediction History"])

# ── Simulation / Training Tab ────────────────────────────────────────────────
with tab1:
    st.markdown("### 1. Model Configuration")
    
    MODEL_INFO = {
        "Linear Regression": {
            "icon": "📏",
            "desc": "Best for linear trends. Fast and interpretable.",
            "color": "#818cf8",
        },
        "Polynomial Regression": {
            "icon": "〰️",
            "desc": "Captures non-linear curves via degree-2 features.",
            "color": "#c084fc",
        },
        "Random Forest": {
            "icon": "🌲",
            "desc": "Ensemble of 200 trees. Robust against outliers.",
            "color": "#34d399",
        },
        "Gradient Boosting": {
            "icon": "⚡",
            "desc": "Sequential boosting for high-precision modeling.",
            "color": "#f59e0b",
        },
    }

    model_cols = st.columns(len(MODEL_INFO))
    current_model = st.session_state.get("selected_model", "Linear Regression")

    for idx, (name, info) in enumerate(MODEL_INFO.items()):
        with model_cols[idx]:
            selected = (current_model == name)
            border = info["color"] if selected else "rgba(139, 92, 246, 0.1)"
            bg = "rgba(139, 92, 246, 0.15)" if selected else "rgba(15, 23, 42, 0.4)"
            st.markdown(f"""
            <div style="border:1.5px solid {border}; background:{bg};
                        border-radius:14px; padding:1rem; text-align:center;
                        transition: 0.3s; min-height:130px; backdrop-filter:blur(8px);">
                <div style="font-size:1.8rem; margin-bottom:0.4rem;">{info['icon']}</div>
                <div style="font-weight:700; color:{info['color'] if selected else '#94a3b8'}; font-size:0.9rem;">{name}</div>
                <div style="color:#64748b; font-size:0.75rem; margin-top:0.4rem; line-height:1.2;">{info['desc']}</div>
            </div>""", unsafe_allow_html=True)

    selected_model = st.selectbox(
        "Select Model Architecture", 
        list(MODEL_INFO.keys()),
        index=list(MODEL_INFO.keys()).index(current_model),
        help="Choose the mathematical algorithm for your prediction."
    )
    st.session_state["selected_model"] = selected_model

    st.divider()
    st.markdown("### 2. Dataset Input")

    c1, c2 = st.columns([2, 1])
    with c1:
        pred_name = st.text_input("Prediction Title", "Strategic Growth Forecast", help="Identify this run in your history.")
    with c2:
        input_method = st.selectbox("Data Source", ["Use System Demo", "Upload CSV", "Manual JSON Entry"])

    input_data = None
    if input_method == "Upload CSV":
        file = st.file_uploader("Upload business dataset (CSV)", type="csv")
        if file:
            csv_df = pd.read_csv(file)
            st.dataframe(csv_df.head(5), use_container_width=True)
            input_data = {"values": csv_df.to_dict(orient="records")}
    elif input_method == "Manual JSON Entry":
        json_str = st.text_area("JSON Payload", '{"values": [{"x": 1, "y": 100}, {"x": 2, "y": 120}]}', height=100)
        try: input_data = json.loads(json_str)
        except: st.error("Invalid JSON format.")
    else:  # Demo
        input_data = {"values": [{"month": i, "value": 1000 + (i*150) + (i**2 * 10)} for i in range(1, 13)]}
        st.info("Using a 12-month synthetic growth dataset for demonstration.")

    st.divider()
    if st.button("🚀 Execute Prediction Engine", use_container_width=True):
        if not input_data:
            st.warning("Data input required.")
        else:
            with st.spinner("Processing deep analytics with BGAI ML Engine..."):
                result = ml_engine.train_and_predict(selected_model, input_data)
            
            if "error" in result:
                st.error(f"Execution Failed: {result['error']}")
            else:
                st.balloons()
                st.success(f"Successfully generated prediction: {pred_name}")
                
                # Metrics Row
                m1, m2, m3, m4 = st.columns(4)
                metrics = result.get("metrics", {})
                m1.metric("R² Accuracy", f"{metrics.get('r2_score', 0):.3f}")
                m2.metric("Mean Abs Error", f"{metrics.get('mae', 0):.1f}")
                m3.metric("RMS Error", f"{metrics.get('rmse', 0):.1f}")
                m4.metric("Confidence", f"{result.get('confidence', 0)*100:.1f}%")

                # Visualization
                forecast = result.get("forecast", [])
                if forecast:
                    df_fc = pd.DataFrame(forecast)
                    fig = go.Figure()
                    # Confidence Area
                    fig.add_trace(go.Scatter(x=df_fc["step"], y=df_fc["upper"], mode='lines', line=dict(width=0), showlegend=False))
                    fig.add_trace(go.Scatter(x=df_fc["step"], y=df_fc["lower"], mode='lines', fill='tonexty', 
                                            fillcolor='rgba(139, 92, 246, 0.15)', line=dict(width=0), name='Confidence Interval'))
                    # Main Line
                    fig.add_trace(go.Scatter(x=df_fc["step"], y=df_fc["value"], mode='lines+markers', 
                                            line=dict(color='#8b5cf6', width=3), marker=dict(size=8), name='Forecast Path'))
                    fig.update_layout(**PLOTLY_LAYOUT, title="Future Forecast Path")
                    st.plotly_chart(fig, use_container_width=True)

                # Save
                db = database.SessionLocal()
                try:
                    crud.create_prediction(db, schemas.PredictionCreate(name=pred_name, model_type=selected_model, input_data=input_data), 
                                         result, st.session_state["user"]["id"])
                    st.toast("Prediction cached to history.")
                finally: db.close()

# ── History Tab ──────────────────────────────────────────────────────────────
with tab2:
    st.markdown("### 📋 Archive & Results")
    db = database.SessionLocal()
    try:
        history = crud.get_predictions(db, st.session_state["user"]["id"])
        if not history:
            st.info("No historical data found. Start by running a new prediction.")
        else:
            for item in history:
                status_icon = "🔵" if item.status == "completed" else "⚪"
                with st.expander(f"{status_icon} {item.name or 'Unnamed'} — {item.model_type} ({item.created_at.strftime('%Y-%m-%d')})"):
                    c1, c2, c3 = st.columns(3)
                    c1.metric("R² Score", f"{item.accuracy_score:.3f}" if item.accuracy_score else "N/A")
                    c2.metric("Confidence", f"{item.confidence*100:.1f}%" if item.confidence else "N/A")
                    c3.metric("Status", item.status.upper())
                    
                    if item.output_data and "forecast" in item.output_data:
                        h_df = pd.DataFrame(item.output_data["forecast"])
                        fig_h = px.line(h_df, x="step", y="value", color_discrete_sequence=["#a78bfa"])
                        fig_h.update_layout(**PLOTLY_LAYOUT, height=250)
                        st.plotly_chart(fig_h, use_container_width=True)
                    
                    if st.button("Delete Record", key=f"del_{item.id}"):
                        crud.delete_prediction(db, item.id, st.session_state["user"]["id"])
                        st.rerun()
    finally: db.close()
