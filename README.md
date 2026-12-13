# M&E Material Cost Intelligence — Malaysia Official Index Monitor

Monitor official Malaysian mechanical and electrical (M&E) construction material and equipment unit price indices. The Actor reads the OpenDOSM `bci_mechelec_peninsular` and `bci_mechelec_sabah_sarawak` datasets published by the Department of Statistics Malaysia (DOSM), calculates month-on-month (MoM), six-month and year-on-year (YoY) changes, and can detect revisions between runs. DOSM data is available under the [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/) licence. Please attribute DOSM as the source and link to the relevant [Peninsular dataset](https://open.dosm.gov.my/data-catalogue/bci_mechelec_peninsular) or [Sabah and Sarawak dataset](https://open.dosm.gov.my/data-catalogue/bci_mechelec_sabah_sarawak).

## Important data notes

> **Index ≠ Supplier Quote.** These are official statistical unit price indices with base period `2023-01=100`. They are not suppliers’ actual transaction quotes, project quotations or current market prices. This Actor does not combine geographies into a national index because DOSM does not provide official weights for doing so.
>
> DOSM publishes the series monthly. This Actor checks for data on each run, but does not provide real-time updates or push notifications. DOSM may revise data for the most recent 12 months in later monthly releases. Revision detection compares values with the earlier snapshot stored by a previous run.
>
> Several series can keep the same index value for consecutive months during the inspection period. This can occur for specification-specific series, including some busduct, generator, air-conditioning and pump series, and should not by itself be interpreted as a feed error.

## Quick start

Start with the defaults to return the latest available month for all official series. The named snapshot store is optional. Leave it blank for a first run without cross-run revision checks.

```json
{}
```

To enable durable cross-run revision detection and the charging ledger, provide a named Key-Value Store that this Actor run can access:

```json
{
  "snapshotStoreName": "me-material-cost-history"
}
```

For repeat monitoring, reuse the same named store and run the Actor after each monthly data release. A `latest` run selects the latest available observation for every official `(region, item)` series. Select `history` to retrieve a date range, or `changes` to select revisions and records meeting a monthly or annual change threshold. Supported geographies are `all`, `peninsular`, `sabah`, `sarawak` and `sabah_sarawak`. The Sabah-and-Sarawak dataset preserves DOSM's joint `Sabah & Sarawak` series separately from the state series.

## Billing and storage

The Actor uses the `index-record` pay-per-event charge for output records. With a named snapshot store, each record value state is charged at most once after a successful charge is confirmed in the ledger. Subsequent scheduled runs that find no new monthly data and no qualifying changes produce no record charge. A run without a usable named store degrades to ordinary data output and reports that snapshot checks and durable charge tracking are unavailable.

The cost depends on the number of new record value states selected for output and the Actor's configured event price. At most, a full first `latest` run covers the current 76 official region-and-item series. Subsequent latest-mode monthly runs generally charge only newly published observations. `changes` mode with a threshold can select fewer records. For a periodic inspection, even a complete historical backfill of the fixture's 3,496 rows remains below Apify's $5 monthly free usage allowance at the platform's standard per-event pricing of $0.25 per 1,000 events. Actual charges depend on the account's current Actor pricing and other Apify usage. Check the run usage before relying on an estimate.

The snapshot and charge-intent ledger use KVS writes as separate operations. Concurrent runs writing to the same named KVS can race between loading and saving the ledger, so the storage does not provide atomic multi-run claims for each record. Schedule shared-store monitoring serially when avoiding duplicate charges is important.

## Example output

This representative, anonymized record uses the fixture's October 2026 Peninsular busduct observation. It illustrates nullable changes and the revision fields. A new month without a prior snapshot has no revision check applied.

```json
{
  "record_id": "MY|PENINSULAR|busduct|2026-10",
  "country": "MY",
  "region": "PENINSULAR",
  "item": "busduct",
  "item_label": "Busduct",
  "date": "2026-10-01",
  "index_value": 172.815983,
  "base_period": "2023-01",
  "mom_change_pct": 0.0,
  "yoy_change_pct": 72.82,
  "six_month_change_pct": 11.71,
  "revision_detected": false,
  "previous_published_value": null,
  "revision_delta": null,
  "revision_check_applied": false,
  "source_agency": "Department of Statistics Malaysia",
  "source_dataset": "bci_mechelec_peninsular",
  "source_url": "https://storage.dosm.gov.my/bci/bci_mechelec_peninsular.csv",
  "retrieved_at": "2026-12-14T04:00:00+00:00"
}
```

## Dataset fields

| Field | Meaning |
| --- | --- |
| `record_id` | Stable ID composed of country, official region, item code and observation month. |
| `region` | `PENINSULAR`, `SABAH`, `SARAWAK` or the official joint series `SABAH_SARAWAK`. |
| `item`, `item_label` | DOSM item code and readable label. Unknown future codes remain in the data with a title-cased label. |
| `date`, `index_value` | Observation month, stored as its first day, and DOSM's published index value. |
| `base_period` | Index base month, `2023-01`. |
| `mom_change_pct` | Percentage change from the exact prior calendar month. |
| `six_month_change_pct` | Percentage change from six calendar months earlier. |
| `yoy_change_pct` | Percentage change from twelve calendar months earlier. |
| `revision_detected` | Whether the value differs from the same record in the loaded snapshot by more than `1e-6`. |
| `previous_published_value`, `revision_delta` | Earlier index value and current-minus-earlier value when a revision is detected. |
| `revision_check_applied` | Whether a prior value was available and checked. |
| `source_agency`, `source_dataset`, `source_url` | Publisher and official OpenDOSM source details. |
| `retrieved_at` | UTC timestamp when the source data was fetched. |

Unavailable comparison periods and prior snapshot values are JSON `null`, not zero. Percentage changes are rounded to two decimal places. A revision delta is rounded to four decimal places.

## Calling the Actor

### Python with `apify-client`

Install the client and set `APIFY_TOKEN` in your environment. Replace the Actor ID with the ID available to your account.

```python
import os

from apify_client import ApifyClient

client = ApifyClient(os.environ["APIFY_TOKEN"])
run = client.actor("lingfong/me-material-cost-intelligence").call(
    run_input={
        "run_mode": "latest",
        "geography": "all",
        "items": [],
        "snapshotStoreName": "me-material-cost-history",
    }
)

if run is None:
    raise RuntimeError("Actor run did not return run information")

for row in client.dataset(run["defaultDatasetId"]).iterate_items():
    print(row["record_id"], row["index_value"], row["mom_change_pct"])
```

### HTTP API

The Apify API accepts the Actor ID, API token and JSON input. See the [Run Actor API](https://docs.apify.com/api/v2/actor-run-post) for options and authentication details.

```bash
curl -X POST "https://api.apify.com/v2/acts/lingfong~me-material-cost-intelligence/runs?token=$APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"run_mode":"latest","geography":"all","items":[],"snapshotStoreName":"me-material-cost-history"}'
```

To retrieve results after the run completes, use the returned run's default dataset ID:

```bash
curl "https://api.apify.com/v2/datasets/$DATASET_ID/items?token=$APIFY_TOKEN&format=json"
```

### n8n

Use an HTTP Request node with method `POST`, URL `https://api.apify.com/v2/acts/lingfong~me-material-cost-intelligence/runs`, and a JSON body such as:

```json
{
  "run_mode": "latest",
  "geography": "all",
  "items": [],
  "snapshotStoreName": "me-material-cost-history"
}
```

Pass the Apify token using the node's authentication or a protected `token` query parameter. For a synchronous workflow, call the [run Actor synchronously endpoint](https://docs.apify.com/api/v2/actor-run-sync-post) and request JSON output. For longer runs, start the Actor, wait for its run to finish, then fetch items from its default dataset.

## Source verification and local tests

The checked-in fixtures are complete copies of the official files verified on 2026-12-14 (Singapore time). They contain 1,334 Peninsular rows and 2,162 Sabah-and-Sarawak rows for January 2023 through October 2026, with 29 item codes in both files. The Sabah-and-Sarawak fixture includes 828 Sabah rows, 828 Sarawak rows and 506 joint-series rows.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pytest -q
```

## AI Agent Skill Usage

Import this repository's [SKILL.md](SKILL.md) into your agent's skill library. Invoke `me-material-cost-intelligence` for DOSM M&E index lookups, monthly or annual changes, or published revisions. The skill lists supported item codes and geographies and explains how to call the Apify Actor.
