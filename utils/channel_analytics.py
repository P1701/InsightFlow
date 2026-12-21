"""Renewal opportunities attributed to each member's original acquisition source."""

import pandas as pd

from .membership_periods import (
    _renewal_summary,
    classify_renewal_outcomes,
    validate_membership_periods,
)


def merge_membership_sources(history, members_df):
    """Attach one original source per period without dropping unmatched IDs."""
    lookup = members_df[["member_id", "source"]].copy()
    periods = history.drop(columns=["source"], errors="ignore").copy()
    for table in (periods, lookup):
        ids = table["member_id"].astype("string").str.strip()
        if ids.fillna("").eq("").any():
            raise ValueError("Missing member_id.")
        table["member_id"] = ids
    lookup["source"] = lookup["source"].astype("string").str.strip()
    if lookup.source.fillna("").eq("").any():
        raise ValueError("Every member needs an acquisition source.")

    joined = periods.merge(lookup, on="member_id", how="left",
                           validate="many_to_one", indicator=True)
    missing = joined.loc[joined["_merge"] == "left_only", "member_id"]
    if not missing.empty:
        raise ValueError(f"Unknown member IDs: {missing.unique().tolist()}")
    return joined.drop(columns="_merge")


def calculate_channel_renewal_kpis(periods_df, members_df, *, as_of_date,
                                  reporting_month=None, grace_days=30):
    """Return one row per acquired source. Supply complete history, not a month slice.

    Acquired members are distinct people through the cutoff. The optional YYYY-MM
    filter applies only to expiration dates. Unprefixed counts/rates use all due
    periods. Finalized columns include only windows closed before the cutoff.
    Rates are fractions, missing when no opportunities qualify.
    """
    if "source" not in members_df:
        raise ValueError("Missing source column.")
    periods, errors = validate_membership_periods(periods_df, members_df)
    if errors:
        raise ValueError(" ".join(errors))
    history = classify_renewal_outcomes(periods, as_of_date=as_of_date, grace_days=grace_days)
    cutoff = pd.Timestamp(as_of_date).normalize()
    joined = merge_membership_sources(history, members_df)
    # An advance confirmation can precede the member's first day of coverage.
    acquired = joined.loc[joined.start_date <= cutoff].groupby("source").member_id.nunique()
    due = joined.loc[joined.renewal_due]
    if reporting_month is not None:
        month = pd.Period(reporting_month, freq="M")
        if pd.isna(month) or str(month) != str(reporting_month):
            raise ValueError("Use YYYY-MM for reporting_month.")
        due = due.loc[due.end_date.dt.to_period("M") == month]

    def summarize(rows):
        # Keep channels with no opportunities, including entirely empty reports.
        empty = _renewal_summary(rows.iloc[:0])
        summaries = {
            source: _renewal_summary(group)
            for source, group in rows.groupby("source")
        }
        return pd.DataFrame(
            [summaries.get(source, empty) for source in acquired.index],
            index=acquired.index, columns=list(empty),
        )

    provisional = summarize(due).drop(columns="lapse_rate")
    closed = summarize(due.loc[due.renewal_deadline < cutoff])
    report = acquired.rename("acquired_members").to_frame().join(provisional)
    report = report.join(closed.add_prefix("finalized_"))
    report["open_windows"] = report.eligible - report.finalized_eligible
    return report.reset_index()
