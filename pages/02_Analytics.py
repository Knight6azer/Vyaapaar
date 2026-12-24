"""
02_Analytics.py — BGAI Analytics
================================
Multi-dimensional visualization, filtering, and CSV export.
"""
import io

import pandas as pd
import plotly.express as px
import streamlit as st

from backend import crud, database

# ── Auth Guard ──────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.warning("🔒 Please login from the main page.")
    st.stop()

st.title("📈 Analytics")
st.caption("Multi-dimensional visualization and exploration of your business records.")

user_id = st.session_state["user"]["id"]
with database.get_db_session() as db:
    raw_data = crud.get_business_data(db, user_id)

if not raw_data:
    st.info("No data available yet. Add records in **CRM** or generate demo data in **Integrations**.")
    st.stop()


def _safe_float(val) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


# ── Build DataFrame ──────────────────────────────────────────────────────────
rows = []
for item in raw_data:
    d = item.data if isinstance(item.data, dict) else {}
    rows.append({
        "id": item.id,
        "data_type": item.data_type,
        "timestamp": pd.to_datetime(item.timestamp, errors="coerce"),
        "region": str(d.get("region", "Unknown")),
        "value": _safe_float(d.get("value", 0)),
        "date": str(d.get("date", "")),
    })
df = pd.DataFrame(rows).dropna(subset=["timestamp"])

if df.empty:
    st.warning("Existing records do not contain valid timestamps to chart.")
    st.stop()

# ── Sidebar Filters ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🔍 Filters")
    types_avail = ["All"] + sorted(df["data_type"].unique().tolist())
    sel_type = st.selectbox("Data Type", types_avail)

    min_date = df["timestamp"].min().date()
    max_date = df["timestamp"].max().date()
    date_range = st.date_input(
        "Date Range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

# Apply filters
df_f = df.copy()
if sel_type != "All":
    df_f = df_f[df_f["data_type"] == sel_type]
if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
    df_f = df_f[
        (df_f["timestamp"].dt.date >= date_range[0])
        & (df_f["timestamp"].dt.date <= date_range[1])
    ]

# ── Export & Stats ───────────────────────────────────────────────────────────
c_stat, c_dl = st.columns([2, 1])
with c_stat:
    st.markdown(f"**{len(df_f)}** records match your current filters.")

with c_dl:
    csv_buffer = io.StringIO()
    df_f.to_csv(csv_buffer, index=False)
    st.download_button(
        "⬇ CSV Export",
        data=csv_buffer.getvalue(),
        file_name="bgai_analytics_export.csv",
        mime="text/csv",
        use_container_width=True,
        disabled=df_f.empty,
    )

st.divider()

if df_f.empty:
    st.info("No records match the selected filters. Adjust the data type or date range.")
    st.stop()

# ── 4-Chart Layout ──────────────────────────────────────────────────────────
PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font_color="#cbd5e1",
    xaxis=dict(showgrid=False),
    yaxis=dict(gridcolor="rgba(255,255,255,0.06)"),
    margin=dict(t=30, b=20, l=10, r=10),
)
COLORS = px.colors.sequential.Purpor

col1, col2 = st.columns(2)

with col1:
    st.markdown("#### 🥧 Records by Type")
    fig1 = px.pie(df_f, names="data_type", color_discrete_sequence=COLORS, hole=0.5)
    fig1.update_layout(**PLOTLY_LAYOUT)
    st.plotly_chart(fig1, use_container_width=True)

with col2:
    st.markdown("#### 📅 Upload Timeline")
    daily = df_f.set_index("timestamp").resample("D")["id"].count().reset_index()
    daily.columns = ["date", "count"]
    fig2 = px.area(daily, x="date", y="count", color_discrete_sequence=["#38bdf8"])
    fig2.update_layout(**PLOTLY_LAYOUT)
    st.plotly_chart(fig2, use_container_width=True)

col3, col4 = st.columns(2)

with col3:
    st.markdown("#### 🌍 Value by Region")
    if df_f["value"].sum() > 0:
        reg_df = df_f.groupby("region")["value"].sum().reset_index()
        fig3 = px.bar(
            reg_df,
            x="region",
            y="value",
            color="region",
            color_discrete_sequence=px.colors.sequential.Plotly3,
            labels={"value": "Total Value ($)"},
        )
        fig3.update_layout(**PLOTLY_LAYOUT, showlegend=False)
        st.plotly_chart(fig3, use_container_width=True)
    else:
        st.info("Insufficient positive value data for regional breakdown.")

with col4:
    st.markdown("#### 💡 Value Distribution")
    if df_f["value"].sum() > 0:
        fig4 = px.box(
            df_f,
            x="data_type",
            y="value",
            color="data_type",
            color_discrete_sequence=px.colors.qualitative.Prism,
            labels={"value": "Value ($)"},
        )
        fig4.update_layout(**PLOTLY_LAYOUT, showlegend=False)
        st.plotly_chart(fig4, use_container_width=True)
    else:
        st.info("No positive value data available for distribution plot.")

st.divider()

# ── Summary Statistics ────────────────────────────────────────────────────────
st.markdown("#### 📋 Summary Statistics")
stats_df = (
    df_f.groupby("data_type")["value"]
    .agg(Count="count", Total="sum", Mean="mean", Max="max", Min="min")
    .round(2)
    .reset_index()
)
stats_df.columns = ["Type", "Count", "Total ($)", "Mean ($)", "Max ($)", "Min ($)"]
st.dataframe(stats_df, use_container_width=True, hide_index=True)

st.divider()

# ── Record Deep Dive ───────────────────────────────────────────────────────────
with st.expander("🔬 Record Deep Dive"):
    selected_id = st.selectbox("Select Record ID to Inspect", df_f["id"].tolist())
    if selected_id is not None:
        rec_raw = next((r for r in raw_data if r.id == selected_id), None)
        if rec_raw:
            payload = rec_raw.data if isinstance(rec_raw.data, dict) else {}
            col_l, col_r = st.columns(2)
            with col_l:
                st.write(f"**Data Type:** {rec_raw.data_type}")
                st.write(f"**Timestamp:** {rec_raw.timestamp.strftime('%Y-%m-%d %H:%M')}")
            with col_r:
                st.write(f"**Region:** {payload.get('region', '—')}")
                st.write(f"**Value:** ${_safe_float(payload.get('value', 0)):,.2f}")
            st.markdown("**Structured Data Payload:**")
            st.json(rec_raw.data)
