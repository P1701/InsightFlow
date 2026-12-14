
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
