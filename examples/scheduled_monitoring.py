# Demonstration only. Run once per DOSM release from a serial scheduler.
# Reuse the same named key-value store across runs. A limited-permission run can
# use storage created by this Actor, but a name alone does not grant access to
# another store. Without usable storage, threshold selection still works and
# RUN_SUMMARY reports the issue. The first run establishes a revision baseline.

import json
import os
from datetime import datetime, timedelta, timezone

from apify_client import ApifyClient


def main() -> None:
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token or token == "YOUR_APIFY_TOKEN":
        raise SystemExit("Set APIFY_TOKEN to your own API token from Apify Console (placeholder: YOUR_APIFY_TOKEN).")

    # Include the preceding 12 calendar months and any available current-month rows.
    today = datetime.now(timezone(timedelta(hours=8)))
    run_input = {
        "run_mode": "changes",
        "date_from": f"{today.year - 1:04d}-{today.month:02d}",
        "include_metrics": True,
        "detect_revisions": True,
        "change_threshold_pct": 5,
        "snapshotStoreName": "me-material-cost-monthly-monitor",
    }
    client = ApifyClient(token)
    run = client.actor("lingfong/me-material-cost-intelligence").call(run_input=run_input)
    if run is None:
        raise SystemExit("Apify did not return run information.")

    print(f"run_id: {run['id']}")
    print(f"status: {run['status']}")
    if run["status"] != "SUCCEEDED":
        raise SystemExit("Check the run log in Apify Console.")

    store = client.key_value_store(run["defaultKeyValueStoreId"])
    summary = store.get_record("RUN_SUMMARY")
    if summary is None:
        raise SystemExit("The run did not publish RUN_SUMMARY.")
    print(json.dumps(summary["value"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
