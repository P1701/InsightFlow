
import altair as alt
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

title, controls = st.columns([3, 1], vertical_alignment="center")
with title:
    st.title("InsightFlow")
    st.caption("Growth & operations  ·  Fictional demonstration data")

overview, membership, outreach, support, management = st.tabs([
    "Overview", "Membership", "Outreach", "Registration Support", "Data Management"
])

with management:
    st.subheader("Registration support data")
    st.caption("Upload fictional records only. Clear the upload to restore the sample.")
    uploaded_file = st.file_uploader(
        "Upload registration support data", type=["csv", "xlsx"]
    )
    with st.expander("File requirements"):
        st.write("Include these column names in the first row.")
        st.code("request_id,request_date,issue_type,resolution_status,duration_minutes", language=None)
        st.write("Use unique IDs, valid dates (YYYY-MM-DD), and nonnegative minutes. "
                 "Choose Resolved or Follow-up Needed for each request.")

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
        management.error("Could not read data/support_requests.csv. Check the sample file.")
    else:
        management.error("Could not read the upload. Use a UTF-8 CSV or a valid .xlsx "
                 "workbook with column names in the first row.")
else:
    support_df, errors = validate_support_data(raw_support)
    for error in errors:
        management.error(error)


# Load membership data
df = load_membership_data("data/members.csv")

# Calculate membership metrics
total_members, active_members = calculate_membership_metrics(df)


available_months = sorted(
    df["join_month"].astype(str).unique(),
    reverse=True
)

# Let the user select a month
selected_month = controls.selectbox(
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

# Without an explicit data cutoff, use the latest recorded join.
latest_join = df["join_date"].max()
partial_month = current_month == latest_join.to_period("M") and not latest_join.is_month_end
comparison = "previous month"
if partial_month:
    if latest_join.day <= previous_month.days_in_month:
        previous_window = (
            (df["join_month"] == previous_month)
            & (df["join_date"].dt.day <= latest_join.day)
        )
        previous_count = df.loc[previous_window, "member_id"].nunique()
        comparison = f"{previous_month.strftime('%b')} 1–{latest_join.day}"
    else:
        # A shorter prior month cannot supply an equal comparison window.
        previous_count = None

# Calculate percentage growth
if previous_count is None:
    growth_text = "N/A — prior month was shorter"
elif previous_count > 0:
    growth_rate = (
        (current_count - previous_count) / previous_count
    ) * 100
    growth_text = f"{growth_rate:+.1f}% vs {comparison}"
else:
    growth_text = f"N/A — no joins in {comparison}"

month_label = current_month.strftime("%B %Y")
source_counts = calculate_members_by_source(filtered_members)


def kpi_row(cards, notes=None):
    """Give each metric an equal share of a bordered row."""
    for column, (label, value, delta) in zip(st.columns(len(cards), border=True), cards):
        column.metric(label, value, delta=delta)
        if notes and label in notes:
            column.caption(notes[label])


with overview:
    st.markdown("#### Membership")
    st.caption(f"Totals cover all records. New members and outreach reflect {month_label}.")
    if partial_month:
        detail = f"{current_month:%b} 1–{latest_join.day}, {current_month.year} ({current_count})"
        if previous_count is not None:
            detail += f" vs {comparison}, {previous_month.year} ({previous_count})"
        st.caption(f"**Provisional growth** · {detail}. "
                   "The latest recorded join sets the cutoff. Figures may change as records arrive.")
    kpi_row([
        ("Total Members", total_members, None),
        ("Active Members", active_members, None),
        ("New Members (provisional)" if partial_month else "New Members", current_count, growth_text),
    ])

if support_df is None:
    for section in (overview, support):
        section.warning("Support metrics unavailable. Review the errors in Data Management.")
else:
    total_requests, resolved_requests, avg_duration = calculate_support_metrics(support_df)
    resolution_rate = f"{resolved_requests / total_requests:.1%}" if total_requests else "N/A"
    resolution_note = f"{resolved_requests:,} of {total_requests:,} requests resolved"
    issue_counts = calculate_issues_by_type(support_df)
    support_source = "Uploaded file" if uploaded_file is not None else "Sample file"
    management.success(f"{support_source} validated · {total_requests:,} requests")
    for section in (overview, support):
        with section:
            st.markdown("#### Registration support")
            st.caption(f"{support_source} · All request dates")
            kpi_row([
                ("Support Requests", total_requests, None),
                ("Resolution Rate", resolution_rate, None),
                ("Avg. Support Time", f"{avg_duration:.1f} min", None),
            ], notes={"Resolution Rate": resolution_note})


def count_chart(data, category, count, color, horizontal=False):
    """Label each bar directly and keep the count axis on whole numbers."""
    axis = alt.Axis(title=None, tickMinStep=1, tickCount=4)
    base = alt.Chart(data)
    if horizontal:
        base = base.encode(
            y=alt.Y(category, type="nominal", sort="-x", title=None),
            x=alt.X(count, type="quantitative", axis=axis),
        )
    else:
        base = base.encode(
            x=alt.X(category, type="ordinal", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y(count, type="quantitative", axis=axis),
        )
    bars = base.mark_bar(color=color, cornerRadiusEnd=4, size=24)
    labels = base.mark_text(
        color="white", fontWeight="bold", align="right" if horizontal else "center",
        dx=-8 if horizontal else 0, dy=0 if horizontal else 12,
    ).encode(text=alt.Text(count, type="quantitative", format=","))
    st.altair_chart((bars + labels).properties(height=200), width="stretch")


def records(label, data):
    with st.expander(f"{label} · {len(data):,} rows"):
        st.dataframe(data, hide_index=True, width="stretch", height="auto")


monthly_growth = monthly_counts.reset_index(name="new_members")
monthly_growth["Month"] = monthly_growth["join_month"].dt.strftime("%b %Y")
if not latest_join.is_month_end:
    monthly_growth.loc[monthly_growth.index[-1], "Month"] += "*"
monthly_growth = monthly_growth[["Month", "new_members"]]

with overview:
    growth_panel, outreach_panel = st.columns(2, border=True)
    with growth_panel:
        st.markdown("**New members by month**")
        count_chart(monthly_growth, "Month", "new_members", "#3659B8")
        if not latest_join.is_month_end:
            st.caption(f"* Partial month through {latest_join:%B %d, %Y}.")
    with outreach_panel:
        st.markdown(f"**Acquisition sources · {month_label}**")
        count_chart(source_counts, "source", "member_count", "#08796F", horizontal=True)

with membership:
    st.subheader("Monthly membership growth")
    st.caption("Unique joins by calendar month · All records")
    count_chart(monthly_growth, "Month", "new_members", "#3659B8")
    if not latest_join.is_month_end:
        st.caption(f"* Partial month through {latest_join:%B %d, %Y}.")
    records("Monthly totals", monthly_growth)
    records("Membership records", df)

with outreach:
    st.subheader("Outreach performance")
    st.caption(f"Unique new members by acquisition source · {month_label}")
    count_chart(source_counts, "source", "member_count", "#08796F", horizontal=True)
    records("Source breakdown", source_counts)
    records("New member records", filtered_members)

if support_df is not None:
    with support:
        st.subheader("Most common support issues")
        count_chart(issue_counts, "issue_type", "request_count", "#6653AD", horizontal=True)
        records("Requests by issue", issue_counts)
        records("Support records", support_df)
