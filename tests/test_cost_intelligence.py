from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio

from src import connector, main
from src.client import AsyncRetryClient
from src.history import CHARGE_EVENT, CHARGE_INTENTS, SNAPSHOT_LEDGER, detect_revisions
from src.metrics import calculate_metrics
from src.models import SOURCE_URLS
from src.normalizer import CSVValidationError, ITEM_LABELS, normalize_csv

PENINSULAR = "bci_mechelec_peninsular"
EAST = "bci_mechelec_sabah_sarawak"
FIXTURES = Path(__file__).parent / "fixtures"
RETRIEVED_AT = "2026-12-14T04:00:00Z"
SEPTEMBER_BUSDUCT = "MY|PENINSULAR|busduct|2026-09"
ORIGINAL = 172.815983
REVISED = 180.123456


@pytest.fixture
def official_csvs():
    return {
        PENINSULAR: (FIXTURES / "peninsular_sample.csv").read_text(encoding="utf-8-sig"),
        EAST: (FIXTURES / "sabah_sarawak_sample.csv").read_text(encoding="utf-8-sig"),
    }


@pytest_asyncio.fixture
async def offline_sources(monkeypatch, official_csvs):
    sources_by_url = {url: dataset for dataset, url in SOURCE_URLS.items()}

    def respond(request):
        contents = official_csvs[sources_by_url[str(request.url)]]
        if isinstance(contents, int):
            return httpx.Response(contents)
        return httpx.Response(200, text=contents)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        monkeypatch.setattr(connector, "AsyncRetryClient", lambda: AsyncRetryClient(attempts=1, client=http))
        yield official_csvs


def test_normalizes_both_complete_official_fixtures(official_csvs):
    west = normalize_csv(official_csvs[PENINSULAR], PENINSULAR, RETRIEVED_AT)
    east = normalize_csv(official_csvs[EAST], EAST, RETRIEVED_AT)
    records = west + east
    assert (len(west), len(east), len(records)) == (1334, 2162, 3496)
    assert Counter(record.region for record in records) == {
        "PENINSULAR": 1334, "SABAH": 828, "SARAWAK": 828, "SABAH_SARAWAK": 506,
    }
    assert {record.item for record in west} == {record.item for record in east} == set(ITEM_LABELS)
    assert len(ITEM_LABELS) == len(set(ITEM_LABELS.values())) == 29
    assert all(record.item_label == ITEM_LABELS[record.item] for record in records)
    assert ITEM_LABELS["switchgears_above_1kv"] == "Switchgears (Above 1kV)"
    assert ITEM_LABELS["cables_underground_120mm_above"] == "Underground Cables (120mm & Above)"
    assert {record.source_dataset for record in west} == {PENINSULAR}
    assert {record.source_dataset for record in east} == {EAST}
    assert all(record.source_url == SOURCE_URLS[record.source_dataset] for record in records)
    assert all(type(record.index_value) is float and record.date.endswith("-01") for record in records)
    ids = {record.record_id for record in records}
    assert len(ids) == len(records)
    assert "MY|PENINSULAR|busduct|2026-10" in ids
    assert "MY|SABAH_SARAWAK|chiller_air_cooled|2026-10" in ids
    assert "MY|SABAH|chiller_air_cooled|2026-10" not in ids
    assert "MY|SARAWAK|chiller_air_cooled|2026-10" not in ids


@pytest.mark.parametrize("observation", ["2026-09", "2026-09-12"])
def test_unknown_item_keeps_code_and_gets_readable_fallback(observation):
    content = f"\ufeffdate,item,index\n{observation},new_equipment_code,103.1\n"
    record, = normalize_csv(content, PENINSULAR, RETRIEVED_AT)
    assert record.date == "2026-09-01"
    assert record.record_id == "MY|PENINSULAR|new_equipment_code|2026-09"
    assert record.item_label == "New Equipment Code"


@pytest.mark.parametrize(("csv_text", "error"), [
    ("date,item,index\n2026-09-01,busduct,\n", "invalid index_value"),
    ("date,item,index\n2026-09-01,busduct,bad\n", "invalid index_value"),
    ("date,item,index\n2026-09-01,busduct,nan\n", "invalid index_value"),
    ("date,item,index\n2026-09-01,busduct,inf\n", "invalid index_value"),
    ("date,item,index\n2026-09-01,busduct,-1\n", "invalid index_value"),
    ("date,item,index\n,busduct,120\n", "invalid date"),
    ("date,item,index\n2026-02-30,busduct,120\n", "invalid date"),
    ("date,item,index\n2026-13,busduct,120\n", "invalid date"),
    ("date,item,index\n2026-09-01,busduct\n", "row does not match the CSV header"),
    ("date,item\n2026-09-01,busduct\n", "expected distinct columns"),
    ("date,item,index\n", "no data rows"),
    ("date,item,index\n2026-09-03,busduct,100\n2026-09-01,busduct,110\n", "duplicate record_id"),
])
def test_invalid_source_rows_raise_validation_error(csv_text, error):
    with pytest.raises(CSVValidationError, match=rf"{PENINSULAR}, line [1-3]: {error}"):
        normalize_csv(csv_text, PENINSULAR, RETRIEVED_AT)


@pytest.mark.asyncio
async def test_connector_retries_exponentially_and_validates_each_source(monkeypatch, official_csvs):
    attempts = Counter()
    delays = []

    def respond(request):
        url = str(request.url)
        attempts[url] += 1
        if url == SOURCE_URLS[EAST] and attempts[url] == 1:
            raise httpx.ReadTimeout("temporary timeout", request=request)
        if url == SOURCE_URLS[EAST] and attempts[url] == 2:
            return httpx.Response(503)
        dataset = EAST if url == SOURCE_URLS[EAST] else PENINSULAR
        return httpx.Response(200, text=official_csvs[dataset])

    async def record_delay(delay):
        delays.append(delay)

    monkeypatch.setattr("src.client.asyncio.sleep", record_delay)
    monkeypatch.setattr("src.client.random.random", lambda: 0)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        monkeypatch.setattr(connector, "AsyncRetryClient", lambda: AsyncRetryClient(client=http))
        results = await connector.fetch_sources()
    assert {source: len(result.records) for source, result in results.items()} == {PENINSULAR: 1334, EAST: 2162}
    assert all(result.error is None for result in results.values())
    assert dict(attempts) == {SOURCE_URLS[PENINSULAR]: 1, SOURCE_URLS[EAST]: 3}
    assert delays == [0.5, 1.0]


def test_metrics_use_exact_calendar_months_and_sort_each_region(official_csvs):
    records = [
        record for dataset, content in official_csvs.items()
        for record in normalize_csv(content, dataset, RETRIEVED_AT) if record.item == "busduct"
    ]
    measured = calculate_metrics(reversed(records))
    west = [record for record in measured if record.region == "PENINSULAR"]
    assert [record.date for record in west] == sorted(record.date for record in west)
    assert (west[-1].mom_change_pct, west[-1].six_month_change_pct, west[-1].yoy_change_pct) == (0.0, 11.71, 72.82)
    sabah = next(record for record in measured if record.region == "SABAH" and record.date == "2026-10-01")
    assert (sabah.mom_change_pct, sabah.six_month_change_pct, sabah.yoy_change_pct) == (0.0, 0.0, 0.0)
    missing_months = {"2026-09-01", "2026-04-01", "2025-10-01"}
    sparse = [record for record in records if record.region != "PENINSULAR" or record.date not in missing_months]
    october = next(record for record in calculate_metrics(sparse) if record.record_id == west[-1].record_id)
    assert october.mom_change_pct is october.six_month_change_pct is october.yoy_change_pct is None


def test_metrics_skip_missing_and_nonpositive_values_and_isolate_sources():
    fixture = "date,item,index\n2026-10-01,busduct,120\n2026-09-01,busduct,110\n"
    october, september = normalize_csv(fixture, PENINSULAR, RETRIEVED_AT)
    for invalid_base in (None, 0.0, -10.0):
        _, result = calculate_metrics([october, replace(september, index_value=invalid_base)])
        assert result.mom_change_pct is None

    object.__setattr__(september, "source_dataset", EAST)
    assert all(record.mom_change_pct is None for record in calculate_metrics([october, september]))


def test_revision_tolerance_and_new_month():
    content = "date,item,index\n2026-09-01,busduct,100.0000009\n2026-10-01,busduct,100\n"
    records = normalize_csv(content, PENINSULAR, RETRIEVED_AT)
    existing, new = detect_revisions(records, {
        SEPTEMBER_BUSDUCT: {"index_value": 100.0, "charged": False, "updated_at": RETRIEVED_AT},
    })
    assert existing.revision_check_applied and not existing.revision_detected
    assert existing.previous_published_value is existing.revision_delta is None
    assert not new.revision_check_applied and not new.revision_detected


class FakeStore:
    def __init__(self):
        self.values = {}
        self.failed_read = None
        self.failed_write = None
        self.writes = Counter()

    async def get_value(self, key):
        if key == self.failed_read:
            raise PermissionError("Limited permissions")
        return deepcopy(self.values.get(key))

    async def set_value(self, key, value):
        self.writes[key] += 1
        if (key, self.writes[key]) == self.failed_write:
            raise PermissionError("Limited permissions")
        self.values[key] = deepcopy(value)


class FakeActor:
    def __init__(self, options=None, store=None):
        self.options = options or {}
        self.store = store or FakeStore()
        self.default_values = {}
        self.rows = []
        self.status = []
        self.opened_names = []
        self.charge_calls = []
        self.events = []
        self.open_error = None
        self.charge_error = None
        self.charge_max = None
        self.kvs_at_charge = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        pass

    async def get_input(self):
        return self.options

    async def open_key_value_store(self, *, name):
        self.opened_names.append(name)
        if self.open_error:
            raise self.open_error
        return self.store

    async def set_status_message(self, message):
        self.status.append(message)

    async def charge(self, *, event_name, count):
        self.events.append("charge")
        self.charge_calls.append((event_name, count))
        self.kvs_at_charge = deepcopy(self.store.values)
        if self.charge_error:
            raise self.charge_error
        return SimpleNamespace(charged_count=self.charge_max if self.charge_max is not None else count)

    async def push_data(self, rows):
        self.events.append("push")
        self.rows.extend(rows)

    async def set_value(self, key, value):
        self.default_values[key] = deepcopy(value)

    @property
    def summary(self):
        return self.default_values[main.RUN_SUMMARY]


def september_input(**overrides):
    return {
        "run_mode": "history", "geography": "peninsular", "items": ["busduct"],
        "date_from": "2026-09", "date_to": "2026-09", "snapshotStoreName": "official-history",
        **overrides,
    }


@pytest.mark.asyncio
async def test_main_latest_outputs_all_series_without_opening_a_named_store(monkeypatch, offline_sources):
    actor = FakeActor()
    monkeypatch.setattr(main, "Actor", actor)
    await main.main()
    assert len(actor.rows) == len({(row["region"], row["item"]) for row in actor.rows}) == 76
    assert {row["date"] for row in actor.rows} == {"2026-10-01"}
    assert not any(row["revision_check_applied"] for row in actor.rows)
    assert actor.opened_names == actor.charge_calls == []
    assert actor.summary["source_rows"] == {PENINSULAR: 1334, EAST: 2162}
    assert actor.summary["records_output"] == 76
    assert "snapshotStoreName is missing" in actor.status[-1]


@pytest.mark.asyncio
async def test_snapshot_revisions_and_charges_once_per_id_and_numeric_state(offline_sources):
    first = FakeActor(september_input())
    await main.run_actor(first)
    assert first.events == ["charge", "push"]
    assert first.charge_calls == [(CHARGE_EVENT, 1)]
    assert first.opened_names == ["official-history"]
    assert first.rows[0]["revision_check_applied"] is False
    assert first.kvs_at_charge[SNAPSHOT_LEDGER][SEPTEMBER_BUSDUCT]["charged"] is False
    assert first.kvs_at_charge[CHARGE_INTENTS][SEPTEMBER_BUSDUCT] == {str(ORIGINAL): False}
    assert first.store.values[SNAPSHOT_LEDGER][SEPTEMBER_BUSDUCT]["charged"] is True
    assert len(first.store.values[SNAPSHOT_LEDGER]) == 1334

    repeat = FakeActor(september_input(), first.store)
    await main.run_actor(repeat)
    assert repeat.events == ["push"]
    assert repeat.rows[0]["revision_check_applied"] is True
    assert repeat.rows[0]["revision_detected"] is False

    original_csv = offline_sources[PENINSULAR]
    offline_sources[PENINSULAR] = original_csv.replace(
        f"2026-09-01,busduct,{ORIGINAL}", f"2026-09-01,busduct,{REVISED}",
    )
    revision = FakeActor(september_input(run_mode="changes", change_threshold_pct=1000), first.store)
    await main.run_actor(revision)
    row, = revision.rows
    assert row["record_id"] == SEPTEMBER_BUSDUCT
    assert row["revision_check_applied"] and row["revision_detected"]
    assert row["previous_published_value"] == ORIGINAL
    assert row["revision_delta"] == 7.3075
    assert revision.charge_calls == [(CHARGE_EVENT, 1)]
    assert revision.summary["revisions_detected"] == revision.summary["charge_events_confirmed"] == 1

    another = FakeActor(september_input(), first.store)
    await main.run_actor(another)
    assert another.charge_calls == []
    offline_sources[PENINSULAR] = original_csv
    reverted = FakeActor(september_input(), first.store)
    await main.run_actor(reverted)
    assert reverted.rows[0]["revision_detected"] is True
    assert reverted.charge_calls == []
    assert first.store.values[SNAPSHOT_LEDGER][SEPTEMBER_BUSDUCT]["charged"] is True


@pytest.mark.parametrize("failure", [503, "date,item,region,index\n2026-09-01,busduct,Sabah,bad\n"])
@pytest.mark.asyncio
async def test_partial_or_invalid_source_preserves_snapshot(offline_sources, failure):
    initial = FakeActor({"snapshotStoreName": "official-history", "items": ["busduct"]})
    await main.run_actor(initial)
    last_good = deepcopy(initial.store.values)
    write_counts = initial.store.writes.copy()

    offline_sources[EAST] = failure
    offline_sources[PENINSULAR] = offline_sources[PENINSULAR].replace(
        f"2026-10-01,busduct,{ORIGINAL}", f"2026-10-01,busduct,{REVISED}",
    )
    partial = FakeActor(initial.options, initial.store)
    await main.run_actor(partial)
    row, = partial.rows
    assert row["region"] == "PENINSULAR" and row["index_value"] == REVISED
    assert row["revision_detected"] and row["revision_check_applied"]
    assert partial.store.values == last_good and partial.store.writes == write_counts
    assert partial.charge_calls == []
    assert not partial.summary["snapshot_updated"]
    assert list(partial.summary["source_errors"]) == [EAST]
    assert "Snapshot preserved" in partial.status[-1]


@pytest.mark.parametrize("failure", ["open", "snapshot-read", "intent-read", "intent-write", "snapshot-write"])
@pytest.mark.asyncio
async def test_limited_permissions_degrade_to_normal_output(offline_sources, failure):
    first = FakeActor(september_input(items=["chiller_air_cooled"]))
    await main.run_actor(first)
    actor = FakeActor(september_input(), first.store)
    if failure == "open":
        actor.open_error = PermissionError("Limited permissions")
    elif failure == "snapshot-read":
        actor.store.failed_read = SNAPSHOT_LEDGER
    elif failure == "intent-read":
        actor.store.failed_read = CHARGE_INTENTS
    else:
        key = CHARGE_INTENTS if failure == "intent-write" else SNAPSHOT_LEDGER
        actor.store.failed_write = (key, actor.store.writes[key] + 1)
    await main.run_actor(actor)
    row, = actor.rows
    assert row["record_id"] == SEPTEMBER_BUSDUCT
    assert row["revision_check_applied"] is False
    assert actor.charge_calls == []
    assert "Limited permissions" in actor.status[-1]
    assert not actor.summary["snapshot_updated"]


@pytest.mark.parametrize("failure", ["charge-timeout", "confirmation-write"])
@pytest.mark.asyncio
async def test_interrupted_charge_never_retries_a_persisted_intent(offline_sources, failure):
    actor = FakeActor(september_input())
    if failure == "charge-timeout":
        actor.charge_error = TimeoutError("charge could have been accepted")
    else:
        actor.store.failed_write = (CHARGE_INTENTS, 2)
    await main.run_actor(actor)
    assert actor.charge_calls == [(CHARGE_EVENT, 1)]
    assert actor.store.values[SNAPSHOT_LEDGER][SEPTEMBER_BUSDUCT]["charged"] is False
    assert actor.store.values[CHARGE_INTENTS][SEPTEMBER_BUSDUCT] == {str(ORIGINAL): False}
    assert len(actor.rows) == 1
    assert actor.summary["charge_issue"] or actor.summary["snapshot_issue"]

    repeat = FakeActor(september_input(), actor.store)
    await main.run_actor(repeat)
    assert repeat.charge_calls == [] and len(repeat.rows) == 1


@pytest.mark.asyncio
async def test_partial_charge_confirms_only_reported_event_count(offline_sources):
    actor = FakeActor(september_input(date_to="2026-10"))
    actor.charge_max = 1
    await main.run_actor(actor)
    assert actor.charge_calls == [(CHARGE_EVENT, 2)]
    assert actor.summary["charge_events_attempted"] == 2
    assert actor.summary["charge_events_confirmed"] == 1
    first, second = actor.rows
    ledger = actor.store.values[SNAPSHOT_LEDGER]
    assert ledger[first["record_id"]]["charged"] is True
    assert ledger[second["record_id"]]["charged"] is False


@pytest.mark.asyncio
async def test_history_geography_and_changes_threshold_and_metrics_flag(offline_sources):
    joint = FakeActor({
        "run_mode": "history", "geography": "sabah_sarawak", "items": ["chiller_air_cooled"],
        "date_from": "2026-09", "date_to": "2026-10", "include_metrics": False,
    })
    await main.run_actor(joint)
    assert joint.summary["source_rows"] == {EAST: 2162}
    assert [row["date"] for row in joint.rows] == ["2026-09-01", "2026-10-01"]
    assert all(row["region"] == "SABAH_SARAWAK" and row["mom_change_pct"] is None for row in joint.rows)

    options = september_input(
        run_mode="changes", date_from="2026-10", date_to="2026-10", snapshotStoreName="",
    )
    default = FakeActor(options)
    await main.run_actor(default)
    assert default.rows == []
    zero = FakeActor({**options, "change_threshold_pct": 0})
    await main.run_actor(zero)
    assert zero.rows[0]["mom_change_pct"] == 0
    threshold = FakeActor({**options, "change_threshold_pct": 72.82, "include_metrics": False})
    await main.run_actor(threshold)
    row, = threshold.rows
    assert row["record_id"] == "MY|PENINSULAR|busduct|2026-10"
    assert row["mom_change_pct"] is row["six_month_change_pct"] is row["yoy_change_pct"] is None


@pytest.mark.asyncio
async def test_detect_revisions_flag_still_updates_the_snapshot_and_billing(offline_sources):
    first = FakeActor(september_input())
    await main.run_actor(first)
    offline_sources[PENINSULAR] = offline_sources[PENINSULAR].replace(
        f"2026-09-01,busduct,{ORIGINAL}", f"2026-09-01,busduct,{REVISED}",
    )
    actor = FakeActor(september_input(detect_revisions=False), first.store)
    await main.run_actor(actor)
    row, = actor.rows
    assert not row["revision_check_applied"] and not row["revision_detected"]
    assert actor.store.values[SNAPSHOT_LEDGER][SEPTEMBER_BUSDUCT]["index_value"] == REVISED
    assert actor.charge_calls == [(CHARGE_EVENT, 1)]
