# M&E Material Cost Intelligence — Malaysia Official Index Monitor

**[Open in Apify Store](https://apify.com/lingfong/me-material-cost-intelligence)** · **[View source on GitHub](https://github.com/HeyBanana410/me-material-cost-intelligence)**

## What this Actor does

Track official Malaysian mechanical and electrical (M&E) construction material and equipment unit price indices published by the Department of Statistics Malaysia (DOSM) through OpenDOSM. Fetch the latest figures for each official series, backfill monthly history, or flag large changes and revisions using a named snapshot store.

## Why use it

- Combine the two source files into one dataset with stable observation IDs and source links.
- Compare monthly, six-month and annual movements using the exact calendar month for each comparison.
- Detect corrections to previously published values by reusing a snapshot store across runs.

## Example output

![M&E Material Cost Intelligence dataset table from a successful Apify run](https://api.apify.com/v2/key-value-stores/rcckjwFRsuqfHjYmn/records/me-output.png?signature=1uGyP8KOSTgGCNelnGZIj)

[Repository PNG](assets/output-example.png)

This fixture-based October 2026 Peninsular busduct record shows the full 19-field dataset output. A newly observed month has no earlier snapshot value to compare.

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

Run status, source errors, snapshot health and event counts are available in `RUN_SUMMARY` in the run's default key-value store.

## How to run

![M&E Material Cost Intelligence default Input in Apify Console](https://api.apify.com/v2/key-value-stores/rcckjwFRsuqfHjYmn/records/me-input.png?signature=7vCUZYkatldBqotekZRQ)

[Repository PNG](assets/input-example.png)

Start the Actor from Apify Store with `{}` to retrieve the latest observation for each region and item. Choose `history` for a date window or `changes` for revisions and threshold monitoring. To compare publications over time, run after each DOSM release and reuse an accessible `snapshotStoreName`.

From a local checkout, install the Python client and set `APIFY_TOKEN` in your shell to your own token from Apify Console. The value below is a placeholder. Keep your actual token out of source files, logs and Git.

```bash
python -m pip install 'apify-client>=2.5,<3'
export APIFY_TOKEN='YOUR_APIFY_TOKEN'
python examples/basic_run.py
python examples/fetch_dataset.py
```

In PowerShell, set it with `$env:APIFY_TOKEN = 'YOUR_APIFY_TOKEN'` and use double quotes around the package requirement. Set `DATASET_ID` to read a particular dataset. If omitted, the fetch example uses the latest successful Actor run visible to your token.

## Use cases

- **Procurement.** Flag monthly equipment index movements for follow-up with suppliers.
- **Quantity surveying.** Track official M&E series for cost escalation reviews and contract reporting.
- **Data pipelines.** Backfill a regional index table and monitor subsequent DOSM revisions.

## Coverage and limitations

The series cover Peninsular Malaysia, Sabah, Sarawak and the official joint Sabah & Sarawak geography, with base **January 2023 = 100**. DOSM publishes monthly and may revise the most recent 12 months. Some specifications under review can remain flat for months. The Actor preserves the published regional series, with no synthesized national aggregate. **Index ≠ supplier quote.** [Peninsular catalogue](https://open.dosm.gov.my/data-catalogue/bci_mechelec_peninsular) · [Sabah & Sarawak catalogue](https://open.dosm.gov.my/data-catalogue/bci_mechelec_sabah_sarawak)

The repository code is open source under the [MIT License](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/LICENSE). The underlying OpenDOSM data is published by the Department of Statistics Malaysia under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Pricing

The Actor uses the `index-record` pay-per-event charge. At **$0.00025 per record ($0.25 per 1,000 records)**, 76 new observations in a full monthly run cost about **$0.019** in record events. An accessible named store tracks each record's published value states across runs and suppresses repeat charge attempts. Check the Store for your effective rate. [Store listing](https://apify.com/lingfong/me-material-cost-intelligence)

## Integrations

### Python examples

- [Run with default input](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/examples/basic_run.py)
- [Fetch the first five dataset records](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/examples/fetch_dataset.py)
- [Monitor monthly revisions and threshold changes](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/examples/scheduled_monitoring.py)

### Technical documentation

- [Input schema](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/docs/input-schema.md)
- [Output schema and run summary](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/docs/output-schema.md)
- [Data sources and attribution](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/docs/data-sources.md)
- [Coverage and limitations](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/docs/limitations.md)
- [Pricing and charge deduplication](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/docs/pricing.md)

### HTTP, n8n and AI agents

For HTTP or n8n, start a run with `POST /v2/acts/lingfong~me-material-cost-intelligence/runs` against `https://api.apify.com`. Send JSON input and use the `Authorization: Bearer` header with your token. Poll the run to completion, then read `GET /v2/datasets/{defaultDatasetId}/items` from the returned dataset ID. In n8n, use an HTTP Request node with a stored Apify credential. [Apify Run Actor API](https://docs.apify.com/api/v2/actor-run-post)

For AI agents, import the [repository skill](https://github.com/HeyBanana410/me-material-cost-intelligence/blob/main/SKILL.md) for supported item codes, geography filters and usage instructions.

### Local tests

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```
