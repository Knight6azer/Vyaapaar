"""
04_CRM.py — BGAI Customer Relationship / Data Management
========================================================
Account-scoped inventory, filtering, manual record entry, deletion, and export.
"""
from datetime import datetime

import pandas as pd
import streamlit as st

from backend import crud, database, schemas

# ── Auth Guard ──────────────────────────────────────────────────────────────
if not st.session_state.get("authentication_status"):
    st.warning("🔒 Please login from the main page.")
    st.stop()

st.title("📂 CRM — Data Manager")
st.caption("Manage, filter, delete, and export your business records.")


def _safe_float(val) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


user_id = st.session_state["user"]["id"]
with database.get_db_session() as db:
    all_data = crud.get_business_data(db, user_id)

tab_v, tab_a = st.tabs(["📋  Inventory & Management", "➕  Manual Data Entry"])

# ── View & Manage Tab ────────────────────────────────────────────────────────
with tab_v:
    if not all_data:
        st.info(
            "Your data vault is empty. Use **Manual Data Entry** to add a record "
            "or **Integrations** to generate synthetic demo data."
        )
    else:
        total_val = sum(
            _safe_float(r.data.get("value", 0))
            for r in all_data
            if isinstance(r.data, dict)
        )
        k1, k2, k3 = st.columns(3)
        k1.metric("Total Records", f"{len(all_data):,}")
        k2.metric("Portfolio Value", f"${total_val:,.2f}")
        k3.metric("Data Diversity", f"{len(set(r.data_type for r in all_data))} Types")

        st.divider()

        f1, f2 = st.columns(2)
        with f1:
            type_f = st.selectbox(
                "Category Filter", ["All"] + sorted({r.data_type for r in all_data})
            )
        with f2:
            regions = sorted({
                str(r.data.get("region", "N/A"))
                for r in all_data
                if isinstance(r.data, dict)
            })
            reg_f = st.selectbox("Regional Filter", ["All"] + regions)

        filtered = all_data
        if type_f != "All":
            filtered = [r for r in filtered if r.data_type == type_f]
        if reg_f != "All":
            filtered = [
                r for r in filtered
                if isinstance(r.data, dict) and str(r.data.get("region", "N/A")) == reg_f
            ]

        if not filtered:
            st.info("No records match the selected filters.")
        else:
            table_rows = []
            for r in filtered:
                payload = r.data if isinstance(r.data, dict) else {}
                table_rows.append({
                    "Record ID": r.id,
                    "Category": r.data_type,
                    "Region": str(payload.get("region", "—")),
                    "Financial Value": f"${_safe_float(payload.get('value', 0)):,.2f}",
                    "Reference Date": str(payload.get("date", "—")),
                    "Captured At": r.timestamp.strftime("%Y-%m-%d %H:%M"),
                })

            df_inv = pd.DataFrame(table_rows)

            col_title, col_ex = st.columns([3, 1])
            with col_title:
                st.markdown(f"**{len(filtered)}** records identified.")
            with col_ex:
                csv_data = df_inv.to_csv(index=False).encode("utf-8")
                st.download_button(
                    "⬇ Download Dataset",
                    data=csv_data,
                    file_name="bgai_crm_export.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

            st.dataframe(df_inv, use_container_width=True, hide_index=True)

            with st.expander("⚠️ Delete Record"):
                st.warning("Deletion is permanent and removes this record from your database.")
                target_id = st.selectbox(
                    "Select Record ID to Delete",
                    [r["Record ID"] for r in table_rows],
                )
                if st.button("Delete Selected Record", use_container_width=True):
                    with database.get_db_session() as db_del:
                        if crud.delete_business_data(db_del, target_id, user_id):
                            st.success(f"Record {target_id} deleted.")
                            st.rerun()
                        else:
                            st.error("Record could not be found.")

# ── Add Record Tab ───────────────────────────────────────────────────────────
with tab_a:
    st.markdown("### Manual Record Creation")
    st.caption("Enter individual business records directly into your local database.")

    with st.form("crm_manual_entry", clear_on_submit=True):
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            n_type = st.selectbox(
                "Data Category",
                ["Sales", "Marketing", "Transactional", "Support", "HR", "Finance"],
            )
            n_reg = st.selectbox(
                "Target Region",
                ["Domestic-North", "Domestic-South", "Domestic-East", "Domestic-West", "Overseas"],
            )
        with f_col2:
            n_val = st.number_input("Numerical Value (USD)", min_value=0.0, value=1500.0, step=50.0)
            n_date = st.date_input("Entry Date", datetime.now())

        n_notes = st.text_area(
            "Record Description / Notes",
            placeholder="Describe the business context for this record...",
        )

        if st.form_submit_button("💾 Save Record", use_container_width=True):
            payload = {
                "region": n_reg,
                "value": float(n_val),
                "date": str(n_date),
                "notes": n_notes.strip(),
                "values": [{"date": str(n_date), "value": float(n_val)}],
            }
            try:
                with database.get_db_session() as db_add:
                    crud.create_business_data(
                        db_add,
                        schemas.BusinessDataCreate(
                            data_type=n_type,
                            data=payload,
                            description=n_notes.strip()[:80],
                        ),
                        user_id,
                    )
                st.success("Record saved.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save record: {exc}")
