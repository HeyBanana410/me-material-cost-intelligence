"""Apify entry point for the OpenDOSM index monitor."""

from dataclasses import asdict, replace
from logging import getLogger

from apify import Actor

from .connector import fetch_sources
from .history import SnapshotLedger, SnapshotUpdate, detect_revisions
from .metrics import calculate_metrics
from .models import IndexRecord, Region

RUN_SUMMARY = "RUN_SUMMARY"
logger = getLogger(__name__)


def _has_change(record: IndexRecord, threshold: float | None) -> bool:
    if record.revision_detected:
        return True
    if threshold is None:
        return record.mom_change_pct not in (None, 0)
    return any(
        change is not None and abs(change) >= threshold
        for change in (record.mom_change_pct, record.yoy_change_pct)
    )


def select_records(records: list[IndexRecord], options: dict) -> list[IndexRecord]:
    geography = options.get("geography", "all")
    items = set(options.get("items") or ())
    mode = options.get("run_mode", "latest")
    eligible = [
        record for record in records
        if (geography == "all" or record.region.lower() == geography)
        and (not items or record.item in items)
    ]
    if mode == "latest":
        latest: dict[tuple[Region, str], IndexRecord] = {}
        for record in eligible:
            key = (record.region, record.item)
            if key not in latest or latest[key].date < record.date:
                latest[key] = record
        return list(latest.values())

    date_from = options.get("date_from")
    date_to = options.get("date_to")
    threshold = options.get("change_threshold_pct")
    return [
        record for record in eligible
        if (not date_from or record.date[:7] >= date_from)
        and (not date_to or record.date[:7] <= date_to)
        and (mode != "changes" or _has_change(record, threshold))
    ]


async def run_actor(actor) -> None:
    options = await actor.get_input() or {}
    results = await fetch_sources(options.get("geography", "all"))
    source_errors = {dataset: result.error for dataset, result in results.items() if result.error is not None}
    for dataset, error in source_errors.items():
        logger.warning("OpenDOSM source %s failed: %s", dataset, error)

    records = [record for result in results.values() for record in result.records]
    include_metrics = options.get("include_metrics", True)
    if include_metrics or options.get("run_mode") == "changes":
        records = calculate_metrics(records)

    store_name = (options.get("snapshotStoreName") or "").strip()
    ledger = None
    snapshot_issue = None
    if store_name:
        try:
            store = await actor.open_key_value_store(name=store_name)
            ledger = await SnapshotLedger.load(store)
        except Exception as error:
            snapshot_issue = f"Unable to open or read snapshot KVS ({type(error).__name__}: {error})"
    else:
        snapshot_issue = "snapshotStoreName is missing"

    if ledger is not None and options.get("detect_revisions", True):
        records = detect_revisions(records, ledger.entries)

    selected = []
    seen_record_ids = set()
    for record in select_records(records, options):
        if record.record_id not in seen_record_ids:
            selected.append(record)
            seen_record_ids.add(record.record_id)

    update = SnapshotUpdate()
    if ledger is not None and not source_errors:
        update = await ledger.update(records, selected, actor)
        snapshot_issue = update.storage_issue

    if snapshot_issue:
        selected = [replace(record, revision_check_applied=False) for record in selected]
    if not include_metrics and options.get("run_mode") == "changes":
        selected = [replace(record, mom_change_pct=None, six_month_change_pct=None, yoy_change_pct=None)
                    for record in selected]

    status = [f"OpenDOSM records: {len(selected)}"]
    if source_errors:
        status.append(f"source failures: {', '.join(source_errors)}. Snapshot preserved")
    if snapshot_issue:
        status.append(f"revision checks and durable charging degraded: {snapshot_issue}")
    if update.charge_issue:
        status.append(update.charge_issue)
    try:
        await actor.set_status_message(". ".join(status))
    except Exception as error:
        logger.warning("Unable to report Actor status: %s", error)

    if selected:
        await actor.push_data([asdict(record) for record in selected])
    await actor.set_value(RUN_SUMMARY, {
        "run_mode": options.get("run_mode", "latest"),
        "source_rows": {dataset: len(result.records) for dataset, result in results.items()},
        "source_errors": source_errors,
        "records_output": len(selected),
        "revision_checks_applied": sum(record.revision_check_applied for record in selected),
        "revisions_detected": sum(record.revision_detected for record in selected),
        "snapshot_updated": update.saved,
        "snapshot_issue": snapshot_issue,
        "charge_events_attempted": update.charge_attempted,
        "charge_events_confirmed": update.charged,
        "charge_issue": update.charge_issue,
    })


async def main() -> None:
    async with Actor:
        await run_actor(Actor)
