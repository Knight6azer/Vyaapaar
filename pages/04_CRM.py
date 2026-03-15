"""
04_CRM.py — BGAI Customer Relationship / Data Management
========================================================
Centralized interface for managing structured business data,
supporting entry, filtering, auditing, and deletion of records.
"""
import io
import streamlit as st
import pandas as pd
from datetime import datetime
from backend import database, crud, schemas

# ── Auth Guard ──────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.warning("🔒 Please login from the main page.")
    st.stop()

st.title("📂 CRM — Data Manager")
st.caption("Manage, audit, and export your business records and customer data structures.")

user_id = st.session_state["user"]["id"]
db = database.SessionLocal()
try:
    all_data = crud.get_business_data(db, user_id)
finally:
    db.close()

tab_v, tab_a = st.tabs(["📋  Inventory & Management", "➕  Manual Data Entry"])

# ── View & Manage Tab ────────────────────────────────────────────────────────
with tab_v:
    if not all_data:
        st.info("💡 Your data vault is empty. Use the 'Add Record' tab to manually enter data or the 'Integrations' page for batch generation.")
    else:
        # KPI Bar
        total_val = sum(float(r.data.get("value", 0)) for r in all_data if isinstance(r.data, dict))
        k1, k2, k3 = st.columns(3)
        k1.metric("Total Records", f"{len(all_data):,}")
        k2.metric("Portfolio Value", f"${total_val:,.2f}")
        k3.metric("Data Diversity", f"{len(set(r.data_type for r in all_data))} Types")

        st.divider()

        # Filtration Logic
        f1, f2, f3 = st.columns([2, 2, 1])
        with f1:
            type_f = st.selectbox("Category Filter", ["All"] + sorted(list(set(r.data_type for r in all_data))))
        with f2:
            reg_f = st.selectbox("Regional Filter", ["All"] + sorted(list(set(r.data.get("region", "N/A") for r in all_data if isinstance(r.data, dict)))))
        
        filtered = all_data
        if type_f != "All":
            filtered = [r for r in filtered if r.data_type == type_f]
        if reg_f != "All":
            filtered = [r for r in filtered if isinstance(r.data, dict) and r.data.get("region") == reg_f]

        # Table Construction
        table_rows = []
        for r in filtered:
            payload = r.data if isinstance(r.data, dict) else {}
            table_rows.append({
                "Record ID": r.id,
                "Category": r.data_type,
                "Region": payload.get("region", "—"),
                "Financial Value": f"${float(payload.get('value', 0)):,.2f}",
                "Reference Date": payload.get("date", "—"),
                "Captured At": r.timestamp.strftime("%Y-%m-%d %H:%M")
            })
        
        df_inv = pd.DataFrame(table_rows)
        
        col_title, col_ex = st.columns([3, 1])
        with col_title: st.markdown(f"**{len(filtered)}** records identified.")
        with col_ex:
            csv_data = df_inv.to_csv(index=False).encode('utf-8')
            st.download_button("⬇ Download Dataset", data=csv_data, file_name="bgai_crm_export.csv", mime="text/csv", use_container_width=True)

        st.dataframe(df_inv, use_container_width=True, hide_index=True)

        # Deletion Audit
        with st.expander("⚠️ Data Audit & Deletion"):
            st.warning("Warning: Deletion is permanent and affects model training history.")
            target_id = st.selectbox("Select Record ID to Purge", [r["Record ID"] for r in table_rows])
            if st.button("Purge Selected Record", use_container_width=True):
                db_del = database.SessionLocal()
                try:
                    if crud.delete_business_data(db_del, target_id, user_id):
                        st.success(f"Record {target_id} purged.")
                        st.rerun()
                finally: db_del.close()

# ── Add Record Tab ───────────────────────────────────────────────────────────
with tab_a:
    st.markdown("### Manual Record Creation")
    st.caption("Enter individual data points directly into the BGAI database.")
    
    with st.form("crm_manual_entry", clear_on_submit=True):
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            n_type = st.selectbox("Data Category", ["Sales", "Marketing", "Transactional", "Support", "HR", "Finance"])
            n_reg  = st.selectbox("Target Region", ["Domestic-North", "Domestic-South", "Domestic-East", "Domestic-West", "Overseas"])
        with f_col2:
            n_val  = st.number_input("Numerical Value (USD)", min_value=0.0, value=1500.0, step=50.0)
            n_date = st.date_input("Entry Date", datetime.now())
        
        n_notes = st.text_area("Record Description / Metadata", placeholder="Describe the business context for this record...")
        
        if st.form_submit_button("💾 Commit Record to Database", use_container_width=True):
            payload = {
                "region": n_reg,
                "value": n_val,
                "date": str(n_date),
                "notes": n_notes,
                "values": [{"date": str(n_date), "value": n_val}]
            }
            db_add = database.SessionLocal()
            try:
                crud.create_business_data(db_add, schemas.BusinessDataCreate(data_type=n_type, data=payload, description=n_notes[:80]), user_id)
                st.success("Record successfully committed.")
                st.rerun()
            except Exception as e:
                st.error(f"Database Error: {e}")
            finally: db_add.close()
