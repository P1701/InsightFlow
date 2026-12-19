
import streamlit as st
import pandas as pd
from utils.data_processing import (
    load_membership_data,
    calculate_membership_metrics,
    calculate_members_by_source,
    validate_support_data,
    calculate_support_metrics,
    calculate_issues_by_type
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


st.subheader("Data Management")

# Allow staff to upload registration support data
uploaded_file = st.file_uploader(
    "Upload registration support data",
    type=["csv", "xlsx"]
)

# Use uploaded data or the fictional sample
source = uploaded_file if uploaded_file is not None else "data/support_requests.csv"
support_df = None
try:
    if uploaded_file is not None and uploaded_file.name.lower().endswith(".xlsx"):
        raw_support = pd.read_excel(source, dtype={"request_id": "string"})
    else:
        raw_support = pd.read_csv(source, dtype={"request_id": "string"})
except Exception:
    # CSV and Excel readers can raise different parser, archive and XML errors.
    if uploaded_file is None:
        st.error("Could not read data/support_requests.csv. Check the sample file.")
    else:
        st.error("Could not read the upload. Use a UTF-8 CSV or a valid .xlsx "
                 "workbook with column names in the first row.")
else:
    support_df, errors = validate_support_data(raw_support)
    for error in errors:
        st.error(error)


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

# Registration support analytics
st.subheader("Registration Support")

if support_df is None:
    st.info("Support metrics are unavailable until the data errors above are fixed.")
    st.stop()

# Calculate support metrics
total_requests, resolved_requests, avg_duration = (
    calculate_support_metrics(support_df)
)

# Display support metrics
col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Support Requests", total_requests)

with col2:
    st.metric("Resolved Requests", resolved_requests)

with col3:
    st.metric("Avg. Support Time", f"{avg_duration:.1f} min")


# Analyze the most common support issues
issue_counts = calculate_issues_by_type(support_df)

# Display support issues chart
st.subheader("Most Common Support Issues")

st.bar_chart(
    issue_counts,
    x="issue_type",
    y="request_count"
)
