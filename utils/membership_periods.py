"""Validation for complete membership histories with inclusive coverage dates."""

import pandas as pd


def validate_membership_periods(periods_df, members_df, *, as_of_date=None):
    """Return (sorted copy, []) or (None, errors).

    Supply the member snapshot date to reconcile Active/Expired status.
    Gaps are allowed. Each member must have at least one period.
    """
    periods = periods_df.copy()
    members = members_df.copy()
    errors = []
    member_fields = {"member_id", "join_date"}
    if as_of_date is not None:
        member_fields.add("status")
    period_fields = {"period_id", "member_id", "start_date", "end_date",
                     "confirmed_date", "membership_type"}
    for name, table, required in [
        ("members", members, member_fields),
        ("periods", periods, period_fields),
    ]:
        missing = required.difference(table.columns)
        if missing:
            errors.append(f"{name} missing columns: {', '.join(sorted(missing))}")
        if table.empty:
            errors.append(f"{name} must contain records.")
    if errors:
        return None, errors

    for table, field, unique in [
        (members, "member_id", True),
        (periods, "member_id", False),
        (periods, "period_id", True),
    ]:
        values = table[field].astype("string").fillna("").str.strip()
        table[field] = values
        if values.eq("").any():
            errors.append(f"Missing {field}.")
        if unique and values.duplicated().any():
            errors.append(f"Duplicate {field} in its primary table.")

    for field in ("join_date", "start_date", "end_date", "confirmed_date"):
        table = members if field == "join_date" else periods
        table[field] = pd.to_datetime(table[field], format="%Y-%m-%d", errors="coerce")
        if table[field].isna().any():
            errors.append(f"Missing or invalid {field}. Use YYYY-MM-DD.")

    known = set(members["member_id"])
    recorded = set(periods["member_id"])
    if recorded - known:
        errors.append(f"Unknown member IDs: {sorted(recorded - known)}")
    if known - recorded:
        errors.append(f"Missing history for: {sorted(known - recorded)}")
    if not periods["membership_type"].isin(["Monthly", "Quarterly", "Annual"]).all():
        errors.append("Invalid membership_type. Use Monthly, Quarterly or Annual.")
    if errors:
        return None, errors

    periods = periods.sort_values(["member_id", "start_date"]).reset_index(drop=True)
    members = members.set_index("member_id")

    def report(mask, message):
        ids = periods.loc[mask, "period_id"]
        if not ids.empty:
            errors.append(f"{message}: {', '.join(ids)}")

    report(periods.end_date < periods.start_date, "End precedes start")
    report(periods.confirmed_date > periods.start_date, "Confirmation after start")
    history = periods.groupby("member_id")
    report(periods.start_date <= history.end_date.shift(), "Overlapping coverage")
    first = history.start_date.min()
    mismatch = first != members.join_date.reindex(first.index)
    if mismatch.any():
        errors.append(f"First start differs from join_date: {first.index[mismatch].tolist()}")

    if as_of_date is not None:
        cutoff = pd.to_datetime(as_of_date, format="%Y-%m-%d", errors="coerce")
        if pd.isna(cutoff):
            return None, errors + ["Invalid as_of_date."]
        report(periods.confirmed_date > cutoff, "Confirmation after snapshot")
        covered = (periods.start_date <= cutoff) & (periods.end_date >= cutoff)
        active_ids = periods.loc[covered, "member_id"]
        expected = pd.Series("Expired", index=members.index)
        expected.loc[active_ids] = "Active"
        mismatch = members.status.fillna("") != expected
        if mismatch.any():
            errors.append(f"Status mismatch: {members.index[mismatch].tolist()}")

    if errors:
        return None, errors
    return periods, []


def classify_renewal_outcomes(periods_df, *, as_of_date, grace_days=30):
    """Classify validated, non-overlapping periods known by the reporting day.

    Validate the full history without snapshot reconciliation before calling.
    Coverage includes the end date. A renewal is due on that date, and the
    grace deadline is inclusive. Early confirmations can resolve an outcome
    before it is due. Filter on renewal_due for due-to-date reporting.
    """
    if type(grace_days) is not int or grace_days < 0:
        raise ValueError("grace_days must be a nonnegative integer.")
    cutoff = pd.to_datetime(as_of_date, format="%Y-%m-%d", errors="coerce")
    if not isinstance(cutoff, pd.Timestamp) or cutoff.tz is not None:
        raise ValueError("Supply a valid as_of_date in YYYY-MM-DD format.")
    cutoff = cutoff.normalize()

    periods = periods_df.copy()
    for field in ("start_date", "end_date", "confirmed_date"):
        periods[field] = pd.to_datetime(periods[field], format="%Y-%m-%d")
        if periods[field].isna().any():
            raise ValueError(f"Missing {field}.")
    # Filter before looking ahead so later confirmations cannot affect history.
    periods = periods.loc[periods.confirmed_date <= cutoff].sort_values(
        ["member_id", "start_date"]
    ).reset_index(drop=True)
    history = periods.groupby("member_id")
    next_start = history.start_date.shift(-1)
    next_confirmation = history.confirmed_date.shift(-1)
    day = pd.Timedelta(days=1)
    deadline = periods.end_date + pd.Timedelta(days=grace_days)
    periods["renewal_deadline"] = deadline
    periods["renewal_due"] = periods.end_date <= cutoff

    continuous = next_start == periods.end_date + day
    on_time = continuous & (next_confirmation <= periods.end_date)
    # A gap within the allowed window counts as late even if booked early.
    qualifies = (next_confirmation <= deadline) & (next_start <= deadline + day)
    periods["renewal_outcome"] = "Not due"
    periods.loc[periods.renewal_due, "renewal_outcome"] = "Pending"
    periods.loc[deadline < cutoff, "renewal_outcome"] = "Lapsed"
    periods.loc[qualifies, "renewal_outcome"] = "Late renewal"
    periods.loc[on_time, "renewal_outcome"] = "On-time renewal"

    # A return belongs to the new period. The missed renewal stays lapsed.
    previous_outcome = history["renewal_outcome"].shift()
    periods["is_reactivation"] = previous_outcome.eq("Lapsed").fillna(False) & (
        periods.start_date <= cutoff
    )
    return periods


def _renewal_summary(periods):
    """Count expiring periods, including repeat opportunities for one member."""
    counts = periods.renewal_outcome.value_counts()
    on_time = int(counts.get("On-time renewal", 0))
    late = int(counts.get("Late renewal", 0))
    lapsed = int(counts.get("Lapsed", 0))
    total = len(periods)
    return {
        "eligible": total,
        "renewed": on_time + late,
        "on_time": on_time,
        "late": late,
        "pending": int(counts.get("Pending", 0)),
        "lapsed": lapsed,
        "renewal_rate": (on_time + late) / total if total else None,
        "on_time_rate": on_time / total if total else None,
        "lapse_rate": lapsed / total if total else None,
    }


def calculate_renewal_kpis(periods_df, *, as_of_date, reporting_month=None, grace_days=30):
    """Summarize validated history through a cutoff, optionally for YYYY-MM expirations.

    Rates are fractions or None for empty denominators. The finalized subset
    excludes ALL open windows. Only a completed month with no open windows
    has a final monthly rate. Reactivations use the returning period's start.
    """
    periods = classify_renewal_outcomes(
        periods_df, as_of_date=as_of_date, grace_days=grace_days
    )
    cutoff = pd.Timestamp(as_of_date).normalize()
    # Follow-up is a snapshot measure independent of the expiration-month filter.
    next_start = periods.groupby("member_id").start_date.shift(-1)
    continuous = next_start == periods.end_date + pd.Timedelta(days=1)
    upcoming = periods.loc[
        (periods.start_date <= cutoff)
        & (periods.end_date > cutoff)
        & (periods.end_date <= cutoff + pd.Timedelta(days=30))
        & ~continuous
    ]
    due = periods.loc[periods.renewal_due]
    returns = periods.loc[periods.is_reactivation]
    month = None
    if reporting_month is not None:
        month = pd.Period(reporting_month, freq="M")
        if pd.isna(month) or str(month) != str(reporting_month):
            raise ValueError("Use YYYY-MM for reporting_month.")
        due = due.loc[due.end_date.dt.to_period("M") == month]
        returns = returns.loc[returns.start_date.dt.to_period("M") == month]

    closed = due.loc[due.renewal_deadline < cutoff]
    provisional = _renewal_summary(due)
    finalized = _renewal_summary(closed)
    # A lapse rate only has a final interpretation once the window closes.
    del provisional["lapse_rate"]
    month_final = (
        month is not None and month.end_time.normalize() <= cutoff
        and len(closed) == len(due) and not due.empty
    )
    return {
        "provisional": provisional,
        "finalized": finalized,
        "open_windows": len(due) - len(closed),
        "month_final": month_final,
        "final_monthly_rate": finalized["renewal_rate"] if month_final else None,
        "expiring_next_30_days": int(upcoming.member_id.nunique()),
        "reactivated_members": int(returns.member_id.nunique()),
    }
