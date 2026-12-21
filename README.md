# InsightFlow

[Open the live demo](https://insightflow-p1701.streamlit.app/)

InsightFlow is a Streamlit dashboard for exploring membership growth, renewals by acquisition channel, and registration support. It runs locally with three bundled CSV files.

**Use fictional data only.** This independent portfolio project uses a fixed demonstration snapshot dated December 19, 2026. It has no live connection to a membership or support system.

## Screenshots

![Overview showing 12 members, 10 active members, and monthly registrations](docs/screenshots/overview.png)

<details>
<summary>Membership · Renewal performance</summary>

![Nine periods due, a provisional renewal rate of 66.7%, and renewal rates by expiration month](docs/screenshots/membership.png)

</details>

<details>
<summary>Outreach · Acquisition and renewal by channel</summary>

![December registrations attributed to Email and Library](docs/screenshots/outreach.png)

![Renewal rates and eligible period counts by acquisition channel](docs/screenshots/channel-renewals.png)

</details>

<details>
<summary>Registration Support · Resolution rate and common issues</summary>

![Ten support requests, 80% resolved, and a breakdown by issue type](docs/screenshots/registration-support.png)

</details>

<details>
<summary>Data Management · Valid sample and upload errors</summary>

![The sample file passes validation with ten support requests](docs/screenshots/data-management.png)

![Upload errors identify duplicate IDs, an invalid date, negative duration, and an unexpected status](docs/screenshots/upload-validation.png)

</details>

## Run locally

Use Python 3.13 (tested with 3.13.1). Open a terminal in the project root, where `app.py` and `data/` are located. The dashboard reads files relative to this directory.

Create and activate a virtual environment on macOS or Linux.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, use these commands instead.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the pinned dependencies and start the app from the activated environment.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL printed by Streamlit, usually [localhost:8501](http://localhost:8501). Press Ctrl+C in the terminal to stop the server. No database, credentials, or uploads are needed to explore the sample.

## Explore the dashboard

| Tab | What you can do |
| --- | --- |
| Overview | Check total, active, and new members, compare new registrations with the previous month, view monthly growth, and see a support resolution summary. |
| Membership | Compare provisional and finalized renewals, inspect the monthly trend, and expand additional metrics, period history, monthly totals, and member records. |
| Outreach | Explore new members by original acquisition source. Compare channel renewal rates, counts, and outcomes for all expiration months or one selected month. |
| Registration Support | Review request volume, resolution rate, average support time, common issues, and individual requests across all dates in the loaded file. |
| Data Management | Upload fictional support records, inspect validation errors, or clear the upload to restore the sample. |

### Reading the reporting periods

- **Acquisition month** in Outreach controls new registrations on Overview and the source breakdown in Outreach. Total and active members use the full member snapshot. Growth measures changes in new registrations, so it does not account for departures.
- **Renewal reporting cutoff** and **reporting basis** stay synchronized between Membership and Outreach. The cutoff excludes later confirmations. It does not change snapshot member counts or filter support requests.
- **Expiration month** filters only the channel renewal analysis. The acquired member count still includes everyone who joined through the cutoff.
- **Monthly renewal chart** always uses all periods due through the cutoff. It marks months provisional while grace windows remain open, even when the cards show finalized results.

### Why the renewal rates differ

Each expiring period contributes one opportunity. A single member can contribute several. A renewal counts as on time when confirmed by expiration with uninterrupted coverage. Qualifying late renewals also count toward the renewal rate. A return after a lapse is tracked separately as a reactivation.

| Basis | Denominator | Sample result on December 19, 2026 |
| --- | --- | --- |
| Provisional | All periods due through the cutoff, including pending renewals | 6 renewed out of 9 (66.7%) |
| Finalized | Only periods whose 30-day grace deadline is strictly before the cutoff | 3 renewed out of 4 (75.0%) |

The deadline itself is included in the grace period. Even an early renewal stays out of the finalized calculation until its window closes. A missing denominator displays as **N/A**. Overall rates use the underlying counts, so a small channel and a large channel receive weight proportional to their eligible periods.

## Try a fictional support upload

Only registration support accepts uploads. Use a UTF-8 CSV or an Excel workbook (`.xlsx`) with these headers in the first row of the first sheet.

```csv
request_id,request_date,issue_type,resolution_status,duration_minutes
DEMO001,2026-12-01,Login,Resolved,10
DEMO002,2026-12-02,Payment,Follow-up Needed,15
```

Use unique, nonblank IDs, valid dates (prefer YYYY-MM-DD), and finite, nonnegative durations in minutes. The validator trims and normalizes the two status labels. Issue categories are open-ended. Invalid files show errors and suppress support results until corrected or cleared. Uploads do not overwrite the bundled CSV files.

## Technology and project structure

| Component | Role |
| --- | --- |
| [app.py](app.py) | Streamlit tabs, shared widget state, KPI cards, expandable tables, and Altair charts |
| [utils/data_processing.py](utils/data_processing.py) | pandas data loading, member and support metrics, and support validation |
| [utils/membership_periods.py](utils/membership_periods.py) | Period validation, renewal classification, and reporting-date calculations |
| [utils/channel_analytics.py](utils/channel_analytics.py) | Validated many-to-one pandas joins and renewal summaries by original source |
| [requirements.txt](requirements.txt) | Pinned packages, including openpyxl for Excel input and PyArrow for tabular data |
| [tests/](tests/) | Python unittest tests and Streamlit AppTest dashboard checks |

## Run tests

From the project root with the environment activated, run the full suite.

```sh
python -B -m unittest discover -s tests -v
```

To run just the interactive dashboard tests, use the filename filter.

```sh
python -B -m unittest discover -s tests -p "test_dashboard.py" -v
```

The suite covers period relationships and dates, grace deadlines, historical reporting, channel reconciliation, CSV and Excel upload recovery, chart data, and synchronized filters. AppTest exercises Streamlit without a running server. Browser layout still needs a visual check.

## Fictional data and limitations

- [members.csv](data/members.csv) contains 12 members, including 10 active members. The latest recorded join is December 7. The app uses that date as a proxy for data completeness and compares December 1–7 with November 1–7. A gap in registrations alone cannot establish when reporting stopped.
- [membership_periods.csv](data/membership_periods.csv) contains 18 confirmed periods. Dates beyond December 19 represent scheduled coverage. The sample assumes inclusive coverage dates, a 30-day renewal grace period, and one original source per member.
- [support_requests.csv](data/support_requests.csv) contains 10 fictional requests. Clearing an upload restores these records.
- The sample is too small to rank channels reliably. Monthly plans create more renewal opportunities than annual plans. Original acquisition source alone cannot establish what caused a renewal.
