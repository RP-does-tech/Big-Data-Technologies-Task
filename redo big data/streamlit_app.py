from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Digital payments dashboard", layout="wide")

DATA_DIR = Path(__file__).resolve().parent / "data"
REQUIRED_FILES = [
    "transactions.csv",
    "customers.csv",
    "locations.csv",
    "merchant_categories.csv",
    "payment_channels.csv",
]


@st.cache_data(show_spinner=False)
def load_csv(filename: str) -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / filename)


missing = [name for name in REQUIRED_FILES if not (DATA_DIR / name).exists()]
if missing:
    st.error("Missing CSV file(s): " + ", ".join(missing))
    st.stop()

transactions = load_csv("transactions.csv")
customers = load_csv("customers.csv")
locations = load_csv("locations.csv")
merchant_categories = load_csv("merchant_categories.csv")
payment_channels = load_csv("payment_channels.csv")

successful = transactions[transactions["transaction_status"] == "Successful"].copy()

st.title("Digital payments dashboard")
st.caption(
    "A simple view of the five CSV files. Revenue charts use successful transactions only."
)

with st.container(horizontal=True):
    st.metric("Payments", f"{len(transactions):,}", border=True)
    st.metric("Successful", f"{len(successful):,}", border=True)
    st.metric("Successful value", f"BND {successful['transaction_value_bnd'].sum():,.0f}", border=True)
    st.metric("Success rate", f"{len(successful) / len(transactions):.1%}", border=True)

# 1. transactions.csv - monthly trend
with st.container(border=True):
    st.subheader("Monthly successful revenue")
    st.caption("transactions.csv")
    monthly = (
        successful.assign(Month=successful["transaction_date"].str.slice(0, 7))
        .groupby("Month", as_index=False)["transaction_value_bnd"]
        .sum()
        .rename(columns={"transaction_value_bnd": "Revenue (BND)"})
    )
    st.bar_chart(
        monthly,
        x="Month",
        y="Revenue (BND)",
        color="#2E86AB",
        sort=False,
        alt="Bar chart of successful revenue by month in 2025",
    )
    best_month = monthly.loc[monthly["Revenue (BND)"].idxmax()]
    st.caption(f"Highest month: {best_month['Month']} · BND {best_month['Revenue (BND)']:,.0f}")

left, right = st.columns(2)

# 2. customers.csv - customer segments
with left:
    with st.container(border=True):
        st.subheader("Customers by segment")
        st.caption("customers.csv")
        by_segment = (
            customers.groupby("customer_segment", as_index=False)
            .size()
            .rename(columns={"size": "Customers"})
            .sort_values("Customers", ascending=False)
        )
        st.bar_chart(
            by_segment,
            x="customer_segment",
            y="Customers",
            horizontal=True,
            color="#F4A261",
            sort=False,
            alt="Bar chart of customer counts by segment",
        )
        st.caption(f"Largest segment: {by_segment.iloc[0]['customer_segment']}")

# 3. locations.csv - number of locations per district
with right:
    with st.container(border=True):
        st.subheader("Locations by district")
        st.caption("locations.csv")
        by_district = (
            locations.groupby("district", as_index=False)["Count of area_name"]
            .sum()
            .rename(columns={"Count of area_name": "Locations"})
            .sort_values("Locations", ascending=False)
        )
        st.bar_chart(
            by_district,
            x="district",
            y="Locations",
            horizontal=True,
            color="#2A9D8F",
            sort=False,
            alt="Bar chart of location counts by district",
        )
        top_district = by_district.iloc[0]
        st.caption(
            f"Most locations: {top_district['district']} ({top_district['Locations']:.0f})"
        )

# 4. merchant_categories.csv - category revenue
with left:
    with st.container(border=True):
        st.subheader("Revenue by merchant category")
        st.caption("merchant_categories.csv + transactions.csv")
        by_category = (
            successful.groupby("merchant_category", as_index=False)["transaction_value_bnd"]
            .sum()
            .merge(merchant_categories, on="merchant_category", how="left")
            .rename(columns={"transaction_value_bnd": "Revenue (BND)"})
            .sort_values("Revenue (BND)", ascending=False)
        )
        st.bar_chart(
            by_category,
            x="merchant_category",
            y="Revenue (BND)",
            horizontal=True,
            color="#9B5DE5",
            sort=False,
            alt="Bar chart of successful revenue by merchant category",
        )
        top_category = by_category.iloc[0]
        st.caption(
            f"Top category: {top_category['merchant_category']} · typical "
            f"BND {top_category['typical_min_value_bnd']:,.0f}–"
            f"{top_category['typical_max_value_bnd']:,.0f}"
        )

# 5. payment_channels.csv - successful payments by channel
with right:
    with st.container(border=True):
        st.subheader("Successful payments by channel")
        st.caption("payment_channels.csv + transactions.csv")
        by_channel = (
            successful.groupby("payment_channel", as_index=False)
            .size()
            .merge(payment_channels, on="payment_channel", how="left")
            .rename(columns={"size": "Payments"})
            .sort_values("Payments", ascending=False)
        )
        st.bar_chart(
            by_channel,
            x="payment_channel",
            y="Payments",
            horizontal=True,
            color="#E76F51",
            sort=False,
            alt="Bar chart of successful payment counts by channel",
        )
        top_channel = by_channel.iloc[0]
        st.caption(
            f"Most used channel: {top_channel['payment_channel']} "
            f"({top_channel['channel_id']})"
        )

st.caption(
    "All 5 CSV files are represented: transactions, customers, locations, merchant categories and payment channels."
)
