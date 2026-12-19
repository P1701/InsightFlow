
import pandas as pd


def load_membership_data(file_path):
    """
    Load membership data and prepare dates for analysis.
    """
    df = pd.read_csv(file_path)

    # Convert join dates into datetime values
    df["join_date"] = pd.to_datetime(df["join_date"])

    # Extract the month each member joined
    df["join_month"] = df["join_date"].dt.to_period("M")

    return df


def calculate_membership_metrics(df):
    """
    Calculate the total and active members.
    """
    total_members = df["member_id"].nunique()

    active_members = df[
        df["status"] == "Active"
    ]["member_id"].nunique()

    return total_members, active_members

def calculate_members_by_source(df):
    """
    Count how many unique members came from each source.
    """
    source_counts = (
        df.groupby("source")["member_id"]
        .nunique()
        .reset_index(name="member_count")
        .sort_values("member_count", ascending=False)
    )

    return source_counts


def validate_support_data(df):
    """Return (cleaned copy, []) or (None, errors) for a support table."""
    required = {"request_id", "request_date", "issue_type",
                "resolution_status", "duration_minutes"}
    missing = required.difference(df.columns)
    if missing:
        return None, ["Missing required columns: " + ", ".join(sorted(missing))]
    if df.empty:
        return None, ["Add at least one support request below the header."]

    clean = df.copy()
    errors = []

    def report(mask, message):
        # The header occupies row 1. Limit long lists in the dashboard.
        rows = mask.fillna(False).to_numpy(dtype=bool).nonzero()[0] + 2
        if len(rows):
            preview = ", ".join(map(str, rows[:10]))
            if len(rows) > 10:
                preview += f" and {len(rows) - 10} more"
            errors.append(f"{message} Rows: {preview}.")

    ids = df["request_id"].astype("string").str.strip()
    blank = ids.isna() | ids.eq("")
    report(blank, "Fill in each missing request_id.")
    report(~blank & ids.duplicated(keep=False), "Duplicate request_id found. Give each request a unique ID.")
    clean["request_id"] = ids

    dates = pd.to_datetime(df["request_date"].astype("string").str.strip(),
                           format="mixed", errors="coerce", utc=True)
    report(dates.isna(), "Enter a valid request_date, for example 2026-12-01.")
    clean["request_date"] = dates

    minutes = pd.to_numeric(df["duration_minutes"].astype("string"), errors="coerce")
    report(minutes.isna() | (minutes < 0) | (minutes == float("inf")),
           "Enter duration_minutes as a number greater than or equal to 0. Infinity is invalid.")
    clean["duration_minutes"] = minutes

    statuses = {"resolved": "Resolved", "follow-up needed": "Follow-up Needed"}
    status = df["resolution_status"].astype("string").str.strip().str.lower()
    clean["resolution_status"] = status.map(statuses)
    report(clean["resolution_status"].isna(),
           "Set resolution_status to Resolved or Follow-up Needed.")

    if errors:
        return None, errors
    return clean, []


def calculate_support_metrics(df):
    """
    Calculate key registration support metrics.
    """

    total_requests = df["request_id"].nunique()

    resolved_requests = df[
        df["resolution_status"] == "Resolved"
    ]["request_id"].nunique()

    avg_duration = df["duration_minutes"].mean()

    return total_requests, resolved_requests, avg_duration

def calculate_issues_by_type(df):
    """
    Count support requests by issue category.
    """
    issue_counts = (
        df.groupby("issue_type")["request_id"]
        .nunique()
        .reset_index(name="request_count")
        .sort_values("request_count", ascending=False)
    )

    return issue_counts
