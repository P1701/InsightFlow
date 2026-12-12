
import streamlit as st
import pandas as pd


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
df = pd.read_csv("data/members.csv")

# Display the membership records
st.subheader("Membership Records")
st.dataframe(df, use_container_width=True)

# Calculate membership metrics
total_members = df["member_id"].nunique()
active_members = df[df["status"] == "Active"]["member_id"].nunique()

# Display metrics
col1, col2 = st.columns(2)

with col1:
    st.metric("Total Members", total_members)

with col2:
    st.metric("Active Members", active_members)


# Convert join_date from text to datetime
df["join_date"] = pd.to_datetime(df["join_date"])

# Create a list of available reporting months
df["join_month"] = df["join_date"].dt.to_period("M")

available_months = sorted(
    df["join_month"].astype(str).unique(),
    reverse=True
)

# Let the user select a month
selected_month = st.selectbox(
    "Select reporting month",
    options=available_months,
    index=0,
    key="reporting_month_v2"
)

# Filter members for the selected month
filtered_members = df[
    df["join_month"].astype(str) == selected_month
]

st.metric(
    "New Members in Selected Month",
    filtered_members["member_id"].nunique()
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
