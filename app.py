
import altair as alt
import streamlit as st
import pandas as pd
from utils.channel_analytics import calculate_channel_renewal_kpis
from utils.membership_periods import (
    calculate_renewal_kpis,
    classify_renewal_outcomes,
    validate_membership_periods,
)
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
selected_month = outreach.selectbox(
    "Acquisition month",
    options=available_months,
    index=0,
    format_func=lambda month: pd.Period(
        month, freq="M"
    ).strftime("%B %Y"),
    key="reporting_month_v2", width=260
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
    st.caption(f"Total and active members · Current snapshot   |   New members · {month_label} (selected in Outreach)")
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
    overview.caption(f"Support · {support_source} · All request dates · {resolution_note} ({resolution_rate})")
    with support:
        st.subheader("Registration support")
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


def renewal_chart(history, cutoff):
    due = history.loc[history.renewal_due].copy()
    if due.empty:
        st.info("No renewals were due by this cutoff.")
        return

    due["renewed"] = due.renewal_outcome.isin(["On-time renewal", "Late renewal"])
    monthly = due.groupby(due.end_date.dt.to_period("M")).agg(
        Due=("period_id", "size"), Renewed=("renewed", "sum"),
        LastDeadline=("renewal_deadline", "max"),
    )
    monthly["Month"] = monthly.index.strftime("%b %Y")
    monthly["Rate"] = monthly.Renewed / monthly.Due
    monthly["Status"] = "Provisional"
    monthly.loc[monthly.LastDeadline < cutoff, "Status"] = "Final"
    bars = alt.Chart(monthly.reset_index(drop=True)).mark_bar(
        cornerRadiusEnd=4, size=36
    ).encode(
        x=alt.X("Month:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Rate:Q", title=None, scale=alt.Scale(domain=[0, 1]),
                axis=alt.Axis(format=".0%", tickCount=5)),
        color=alt.Color("Status:N", title=None, scale=alt.Scale(
            domain=["Final", "Provisional"], range=["#08796F", "#3659B8"])),
        tooltip=["Month:N", "Status:N", "Renewed:Q", "Due:Q",
                 alt.Tooltip("Rate:Q", format=".1%")],
    )
    st.altair_chart(bars.properties(height=200), width="stretch")


def load_renewal_report():
    snapshot = pd.Timestamp("2026-12-19")
    try:
        raw = pd.read_csv("data/membership_periods.csv")
    except (OSError, ValueError):
        st.error("Unable to read data/membership_periods.csv. Check the history file.")
        return
    periods, errors = validate_membership_periods(raw, df, as_of_date=snapshot)
    if errors:
        for error in errors:
            st.error(error)
        return

    return periods, snapshot


def sync_filter(changed_key, other_key):
    # Streamlit calls this before rerunning either tab.
    st.session_state[other_key] = st.session_state[changed_key]


def render_renewal_section(report, key, other_key, render):
    periods, snapshot = report
    date_col, basis_col = st.columns(2)
    cutoff = date_col.date_input(
        "Renewal reporting cutoff", value=snapshot.date(),
        min_value=periods.confirmed_date.min().date(), max_value=snapshot.date(),
        format="YYYY-MM-DD", key=key, on_change=sync_filter, args=(key, other_key),
    )
    basis = basis_col.radio(
        "Reporting basis", ["Provisional", "Finalized"], horizontal=True,
        key=key + "_basis", on_change=sync_filter, args=(key + "_basis", other_key + "_basis"),
    )
    if cutoff is None:
        st.info("Choose a reporting cutoff to see renewals.")
        return
    scope = ("All periods due, including pending renewals" if basis == "Provisional"
             else "Only periods past the 30-day grace deadline")
    st.caption(f"{scope} through {cutoff:%B %d, %Y} · Date and basis shared by Membership and Outreach")
    render(periods, pd.Timestamp(cutoff), basis == "Finalized")


def show_renewals(periods, cutoff, finalized):
    history = classify_renewal_outcomes(periods, as_of_date=cutoff)
    results = calculate_renewal_kpis(periods, as_of_date=cutoff)
    due = results["provisional"]
    closed = results["finalized"]

    def percent(rate):
        return "N/A" if rate is None else f"{rate:.1%}"

    summary = closed if finalized else due
    kpi_row([
        ("Closed windows" if finalized else "Renewals due", summary["eligible"], None),
        ("Renewal rate", percent(summary["renewal_rate"]), None),
        ("Lapsed", closed["lapsed"], None) if finalized else ("Pending", due["pending"], None),
    ], notes={"Renewal rate": f"{summary['renewed']} of {summary['eligible']} renewed"})

    with st.expander("Additional renewal metrics"):
        comparison = pd.DataFrame([
            {"Basis": label, "Eligible": row["eligible"], "Renewed": row["renewed"],
             "Rate": percent(row["renewal_rate"]), "On time": row["on_time"],
             "On-time rate": percent(row["on_time_rate"]), "Late": row["late"],
             "Lapsed": row["lapsed"]}
            for label, row in [("Provisional", due), ("Finalized", closed)]
        ])
        st.dataframe(comparison, hide_index=True, width="stretch")
        st.write(f"Finalized lapse rate **{percent(closed['lapse_rate'])}** · "
                 f"**{results['reactivated_members']}** members reactivated through the cutoff")
        st.caption(f"{results['expiring_next_30_days']} active members expire in the next "
                   "30 days without a confirmed continuous renewal.")

    st.markdown("**Renewal rate by expiration month**")
    st.caption("All periods due through the cutoff, regardless of card selection. "
               "Months stay provisional until all 30-day grace periods close.")
    renewal_chart(history, cutoff)
    for name in ["start_date", "end_date", "confirmed_date", "renewal_deadline"]:
        history[name] = history[name].dt.date
    records("Membership history · Confirmed by cutoff", history)


def show_channel_renewals(periods, cutoff, finalized):
    expirations = periods.loc[periods.end_date <= cutoff, "end_date"]
    months = sorted(expirations.dt.to_period("M").astype(str).unique(), reverse=True)
    month = st.selectbox("Expiration month", ["All months", *months], width=260,
                         help="Filters channel renewals only. Acquisition month is independent.")
    options = dict(as_of_date=cutoff, reporting_month=None if month == "All months" else month)
    try:
        channels = calculate_channel_renewal_kpis(periods, df, **options)
    except ValueError as error:
        st.error(f"Cannot calculate channel renewals. {error}")
        return

    totals = calculate_renewal_kpis(periods, **options)
    summary = totals["finalized" if finalized else "provisional"]
    prefix = "finalized_" if finalized else ""
    denominator = "Closed windows" if finalized else "Periods due"
    rate = summary["renewal_rate"]
    kpi_row([
        (denominator, summary["eligible"], None),
        ("Renewed", summary["renewed"], None),
        ("Renewal rate", "N/A" if rate is None else f"{rate:.1%}", None),
    ])
    table = channels[["source", "acquired_members"]].rename(
        columns={"source": "Channel", "acquired_members": "Acquired"}
    )
    for label, key in [(denominator, "eligible"), ("Renewed", "renewed"),
                       ("On time", "on_time"), ("Late", "late"),
                       ("Pending", "pending"), ("Lapsed", "lapsed")]:
        table[label] = channels[prefix + key]
    table["Rate"] = channels[prefix + "renewal_rate"]
    available = table.dropna(subset=["Rate"])
    if available.empty:
        st.info("No eligible renewal periods for this selection.")
    else:
        chart = alt.Chart(available).mark_bar(color="#08796F", cornerRadiusEnd=4, size=18).encode(
            x=alt.X("Rate:Q", scale=alt.Scale(domain=[0, 1]), title=None,
                    axis=alt.Axis(format=".0%")),
            y=alt.Y("Channel:N", sort="-x", title=None),
            tooltip=["Channel:N", "Renewed:Q", f"{denominator}:Q",
                     alt.Tooltip("Rate:Q", format=".1%")],
        )
        st.altair_chart(chart.properties(height=150), width="stretch")
    table["Rate"] = table["Rate"].map(lambda value: "N/A" if pd.isna(value) else f"{value:.1%}")
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Acquired counts members through the cutoff. Rates count expiring periods, "
               "so one member can contribute several times. Compare small samples with care.")


renewal_report = load_renewal_report()
monthly_growth = monthly_counts.reset_index(name="new_members")
monthly_growth["Month"] = monthly_growth["join_month"].dt.strftime("%b %Y")
if not latest_join.is_month_end:
    monthly_growth.loc[monthly_growth.index[-1], "Month"] += "*"
monthly_growth = monthly_growth[["Month", "new_members"]]

with overview:
    st.markdown("**New members by month**")
    count_chart(monthly_growth, "Month", "new_members", "#3659B8")
    if not latest_join.is_month_end:
        st.caption(f"* Partial month through {latest_join:%B %d, %Y}.")

with membership:
    if renewal_report:
        st.subheader("Renewal performance")
        render_renewal_section(renewal_report, "membership_cutoff", "outreach_cutoff", show_renewals)
    st.markdown("**Membership records · All dates**")
    records("Monthly totals", monthly_growth)
    records("Membership records", df)

with outreach:
    st.subheader("Outreach performance")
    period = f"Through {latest_join:%B %d, %Y} · Partial month" if partial_month else month_label
    st.caption(f"New members by original source · {period}")
    count_chart(source_counts, "source", "member_count", "#08796F", horizontal=True)
    records("Source breakdown", source_counts)
    records("New member records", filtered_members)
    if renewal_report:
        st.divider()
        st.subheader("Renewal effectiveness by channel")
        render_renewal_section(renewal_report, "outreach_cutoff", "membership_cutoff", show_channel_renewals)

if support_df is not None:
    with support:
        st.subheader("Most common support issues")
        count_chart(issue_counts, "issue_type", "request_count", "#6653AD", horizontal=True)
        records("Requests by issue", issue_counts)
        records("Support records", support_df)
