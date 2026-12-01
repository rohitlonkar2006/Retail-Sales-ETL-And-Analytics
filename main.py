from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import psycopg2
import streamlit as st

import analytics
import charts
import database
import etl


st.set_page_config(
    page_title="Retail Sales Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "_sales_csv_uploader_generation" not in st.session_state:
    st.session_state["_sales_csv_uploader_generation"] = 0

st.markdown(
    """
    <style>
    .stApp { background: #0b1120; color: #e5e7eb; }
    [data-testid="stSidebar"] { background: #101a2b; }
    [data-testid="stSidebar"] * { color: #e8eef8; }
    [data-testid="stMetric"] {
        background: #111827; border: 1px solid #263244;
        border-radius: 12px; padding: 16px;
    }
    [data-testid="stMetricLabel"] { color: #94a3b8; }
    [data-testid="stMetricValue"] { color: #f8fafc; }
    h1, h2, h3, p, label, caption { color: #e5e7eb; }
    .block-container { padding-top: 1.6rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def show_connection_error(error: Exception) -> None:
    st.error(f"Could not connect to PostgreSQL: {error}")
    st.info("Set PGHOST, PGPORT, PGDATABASE, PGUSER, and PGPASSWORD, then refresh.")


st.title("Retail Sales Analytics")
st.caption("Explore sales performance across products, channels, cities, and payment modes.")

with st.sidebar:
    st.header("Dashboard controls")
    config = database.get_database_config()
    with st.expander("PostgreSQL connection", expanded=False):
        config["host"] = st.text_input("Host", config["host"])
        config["port"] = st.number_input(
            "Port", min_value=1, max_value=65535, value=config["port"], step=1
        )
        config["database"] = st.text_input("Database", config["database"])
        config["user"] = st.text_input("User", config["user"])
        config["password"] = st.text_input(
            "Password", config["password"], type="password"
        )

    navigation = st.radio("View", ["Overview", "Sales records"])
    with st.form("clear_sales_form"):
        confirm_clear = st.checkbox(
            "I understand this permanently deletes all sales rows from this database."
        )
        clear_requested = st.form_submit_button("Clear all sales data")
    if clear_requested and not confirm_clear:
        st.warning("Confirm the deletion by checking the box above.")

    uploaded_files = st.file_uploader(
        "Upload sales CSV files",
        type=["csv"],
        accept_multiple_files=True,
        key=f"sales_csv_uploader_{st.session_state['_sales_csv_uploader_generation']}",
    )
    refresh = st.button("Refresh dashboard", use_container_width=True)
    if refresh:
        st.rerun()

try:
    with st.spinner("Connecting to PostgreSQL and preparing sales data..."):
        database.initialize_database(config)
        if clear_requested and confirm_clear:
            deleted = database.clear_sales(config)
            st.session_state["_sales_csv_uploader_generation"] += 1
            st.session_state["_sales_clear_message"] = (
                f"Deleted {deleted:,} sales rows from database '{config['database']}'. "
                "Uploading the same CSV again will add its rows back."
            )
            st.rerun()
        if uploaded_files:
            frames = [
                etl.extract_csv(uploaded_file, uploaded_file.name)
                for uploaded_file in uploaded_files
            ]
            uploaded_sales = etl.transform_sales(pd.concat(frames, ignore_index=True))
            if uploaded_sales.empty:
                st.warning("No valid sales rows were found in the uploaded CSV files.")
            else:
                inserted = database.insert_sales(config, uploaded_sales)
                st.sidebar.success(f"Loaded {inserted:,} new orders.")
        elif (
            database.count_sales(config) == 0
            and not database.sample_data_is_disabled(config)
        ):
            sample_path = Path(__file__).parent / "Data" / "retail_sales_sample.csv"
            sample_sales = etl.transform_sales(etl.extract_csv(sample_path, sample_path.name))
            inserted = database.insert_sales(config, sample_sales)
            st.sidebar.success(f"Loaded {inserted:,} sample orders.")

        options = analytics.get_filter_options(config)
except (psycopg2.Error, OSError, ValueError, pd.errors.ParserError) as error:
    show_connection_error(error)
    st.stop()

if clear_message := st.session_state.pop("_sales_clear_message", None):
    st.sidebar.success(clear_message)

if not options["dates"]:
    st.warning("No sales records are available. Upload a CSV file to begin.")
    st.stop()

date_min = options["dates"][0]
date_max = options["dates"][1]
with st.sidebar:
    chosen_dates = st.date_input(
        "Order date range",
        value=(date_min, date_max),
        min_value=date_min,
        max_value=date_max,
    )
    if isinstance(chosen_dates, tuple) and len(chosen_dates) == 2:
        start_date, end_date = chosen_dates
    elif isinstance(chosen_dates, date):
        start_date = end_date = chosen_dates
    else:
        start_date, end_date = date_min, date_max

    selected_categories = st.multiselect("Category", options["categories"])
    selected_cities = st.multiselect("City", options["cities"])
    selected_payments = st.multiselect("Payment mode", options["payment_modes"])
    selected_channels = st.multiselect("Sales channel", options["sales_channels"])

filters = {
    "start_date": start_date,
    "end_date": end_date,
    "categories": selected_categories,
    "cities": selected_cities,
    "payment_modes": selected_payments,
    "sales_channels": selected_channels,
}

try:
    with st.spinner("Querying filtered sales analytics..."):
        summary = analytics.get_summary(config, filters)
        if navigation == "Overview":
            monthly = analytics.get_monthly_revenue(config, filters)
            by_category = analytics.get_revenue_by_category(config, filters)
            top_products = analytics.get_top_products(config, filters)
            by_payment = analytics.get_sales_by_payment_mode(config, filters)
            by_city = analytics.get_revenue_by_city(config, filters)
            by_channel = analytics.get_revenue_by_channel(config, filters)
        else:
            records = analytics.get_sales_records(config, filters)
except psycopg2.Error as error:
    show_connection_error(error)
    st.stop()

if navigation == "Overview":
    kpi_columns = st.columns(4)
    kpi_columns[0].metric("Total Revenue", f"₹{summary['total_revenue']:,.2f}")
    kpi_columns[1].metric("Total Orders", f"{summary['total_orders']:,}")
    kpi_columns[2].metric("Total Units Sold", f"{summary['total_units']:,.0f}")
    kpi_columns[3].metric("Average Order Value", f"₹{summary['average_order_value']:,.2f}")

    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.monthly_revenue(monthly), width="stretch")
    with right:
        st.plotly_chart(charts.revenue_by_category(by_category), width="stretch")

    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.top_products(top_products), width="stretch")
    with right:
        st.plotly_chart(charts.payment_mode_share(by_payment), width="stretch")

    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.revenue_by_city(by_city), width="stretch")
    with right:
        st.plotly_chart(charts.revenue_by_channel(by_channel), width="stretch")
else:
    st.subheader("Detailed sales records")
    st.caption(f"{len(records):,} orders match the selected filters.")
    st.dataframe(
        records,
        hide_index=True,
        width="stretch",
        column_config={
            "gross_revenue": st.column_config.NumberColumn("Gross revenue", format="₹%.2f"),
            "discount_amount": st.column_config.NumberColumn("Discount", format="₹%.2f"),
            "net_revenue": st.column_config.NumberColumn("Net revenue", format="₹%.2f"),
            "unit_price_inr": st.column_config.NumberColumn("Unit price", format="₹%.2f"),
        },
    )
    st.download_button(
        "Download filtered records",
        records.to_csv(index=False).encode("utf-8"),
        file_name="retail_sales_filtered.csv",
        mime="text/csv",
    )
