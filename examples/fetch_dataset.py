"""Read up to five normalized records from an existing Actor run."""

import json
import os

from apify_client import ApifyClient
from apify_shared.consts import ActorJobStatus


def main() -> None:
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token or token == "YOUR_APIFY_TOKEN":
        raise SystemExit("Set APIFY_TOKEN to your own API token from Apify Console (placeholder: YOUR_APIFY_TOKEN).")

    client = ApifyClient(token)
    dataset_id = os.environ.get("DATASET_ID", "").strip()
    if not dataset_id:
        actor = client.actor("lingfong/me-material-cost-intelligence")
        run = actor.last_run(status=ActorJobStatus.SUCCEEDED).get()
        if not run or not run.get("defaultDatasetId"):
            raise SystemExit("No successful run with a default dataset found. Run basic_run.py or set DATASET_ID.")
        dataset_id = run["defaultDatasetId"]

    records = client.dataset(dataset_id).list_items(limit=5).items
    if not records:
        print(f"Dataset {dataset_id} is empty.")
        return

    print(json.dumps(records, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
