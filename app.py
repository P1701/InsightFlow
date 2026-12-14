
import streamlit as st
import pandas as pd
from utils.data_processing import (
    load_membership_data,
    calculate_membership_metrics,
    calculate_members_by_source
)


# Configure the application
st.set_page_config(
    page_title="InsightFlow",
    page_icon="📊",
    layout="wide"
)

# Dashboard heading
st.title("InsightFlow")

st.subheader("Growth & Operations Dashboard")

st.write(
    "An analytics dashboard for tracking membership growth, "
    "outreach performance, and operational support."
)

st.info("Currently using fictional demonstration data.")

# Load membership data
df = load_membership_data("data/members.csv")

# Display the membership records
st.subheader("Membership Records")
st.dataframe(df, width="stretch")

# Calculate membership metrics
total_members, active_members = calculate_membership_metrics(df)


available_months = sorted(
    df["join_month"].astype(str).unique(),
    reverse=True
)

# Let the user select a month
selected_month = st.selectbox(
    "Select reporting month",
    options=available_months,
    index=0,
    format_func=lambda month: pd.Period(
        month, freq="M"
    ).strftime("%B %Y"),
    key="reporting_month_v2"
)

# Filter members for the selected month
filtered_members = df[
    df["join_month"].astype(str) == selected_month
]

# Count new members in each month
monthly_counts = (
    df.groupby("join_month")["member_id"]
    .nunique()
    .sort_index()
)

# Current month's new members
current_month = pd.Period(selected_month, freq="M")
current_count = monthly_counts.get(current_month, 0)

# Previous calendar month's new members
previous_month = current_month - 1
previous_count = monthly_counts.get(previous_month, 0)

# Calculate percentage growth
if previous_count > 0:
    growth_rate = (
        (current_count - previous_count) / previous_count
    ) * 100
    growth_text = f"{growth_rate:+.1f}% vs previous month"
else:
    growth_text = "N/A — no previous-month members"

# Display membership overview
st.subheader("Membership Overview")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Total Members", total_members)

with col2:
    st.metric("Active Members", active_members)

with col3:
    st.metric(
        "New Members",
        current_count,
        delta=growth_text
    )

# Count new members for each month
monthly_growth = (
    df.groupby("join_month")["member_id"]
    .nunique()
    .reset_index(name="new_members")
)

# Convert periods to strings for the chart
monthly_growth["join_month"] = monthly_growth["join_month"].astype(str)

# Display the growth chart
st.subheader("Monthly Membership Growth")

st.bar_chart(
    monthly_growth,
    x="join_month",
    y="new_members"
)

# Outreach analytics
st.subheader("Outreach Performance")

# Calculate members by acquisition source
source_counts = calculate_members_by_source(filtered_members)

# Display the results
st.bar_chart(
    source_counts,
    x="source",
    y="member_count"
)
