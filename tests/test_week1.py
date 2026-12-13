import csv
import json
from collections import Counter
from dataclasses import asdict, fields
from datetime import date
from hashlib import sha256
from math import isfinite
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

from src.models import IndexRecord, SOURCE_URLS

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def test_actor_input_schema():
    actor_dir = ROOT / ".actor"
    actor = json.loads((actor_dir / "actor.json").read_text(encoding="utf-8"))
    schema = json.loads((actor_dir / actor["input"]).read_text(encoding="utf-8"))
    assert actor["name"] == "me-material-cost-intelligence"
    assert schema["schemaVersion"] == 1
    assert set(schema["properties"]) == {
        "run_mode", "geography", "items", "date_from", "date_to", "include_metrics",
        "detect_revisions", "change_threshold_pct", "snapshotStoreName",
    }
    assert "prefill" not in schema["properties"]["snapshotStoreName"]
    assert schema["properties"]["run_mode"]["default"] == "latest"
    assert schema["properties"]["geography"]["default"] == "all"
    Draft7Validator.check_schema(schema)
    validator = Draft7Validator(schema)
    validator.validate({})
    validator.validate({
        "run_mode": "history",
        "geography": "sabah_sarawak",
        "items": ["switchgears_above_1kv"],
        "date_from": "2026-01",
        "date_to": "2026-10",
        "change_threshold_pct": 1.5,
    })
    for invalid in ({"geography": "borneo"}, {"date_from": "2026-13"}, {"change_threshold_pct": -1}):
        assert not validator.is_valid(invalid)


def test_actor_output_and_key_value_store_schemas_are_referenced():
    actor_dir = ROOT / ".actor"
    actor = json.loads((actor_dir / "actor.json").read_text(encoding="utf-8"))
    assert actor["output"] == "./output_schema.json"
    assert actor["storages"] == {
        "dataset": "./dataset_schema.json",
        "keyValueStore": "./key_value_store_schema.json",
    }
    for relative_path in (actor["input"], actor["output"], *actor["storages"].values()):
        assert (actor_dir / relative_path).is_file()

    output = json.loads((actor_dir / actor["output"]).read_text(encoding="utf-8"))
    assert output == {
        "actorOutputSchemaVersion": 1,
        "title": "Output schema",
        "type": "object",
        "properties": {
            "results": {
                "type": "string",
                "title": "Normalized M&E Index Records",
                "template": "{{links.apiDefaultDatasetUrl}}/items",
            },
            "run_summary": {
                "type": "string",
                "title": "Run Summary",
                "template": "{{links.apiDefaultKeyValueStoreUrl}}/records/RUN_SUMMARY",
            },
        },
    }

    key_value_store = json.loads(
        (actor_dir / actor["storages"]["keyValueStore"]).read_text(encoding="utf-8")
    )
    assert key_value_store == {
        "actorKeyValueStoreSchemaVersion": 1,
        "title": "Key-value store schema",
        "collections": {
            "run_summary": {
                "title": "Run Summary",
                "description": "Execution summary, source coverage, record counts, and revision check status.",
                "key": "RUN_SUMMARY",
                "contentTypes": ["application/json"],
            },
        },
    }
    assert key_value_store["collections"]["run_summary"]["key"] == "RUN_SUMMARY"


def test_dataset_schema_matches_model():
    actor_dir = ROOT / ".actor"
    actor = json.loads((actor_dir / "actor.json").read_text(encoding="utf-8"))
    schema = json.loads((actor_dir / actor["storages"]["dataset"]).read_text(encoding="utf-8"))
    record_schema = schema["fields"]
    assert record_schema["$schema"] == Draft7Validator.META_SCHEMA["$id"]
    assert "nullable" not in json.dumps(record_schema)
    assert set(record_schema["properties"]) == set(record_schema["required"]) == {
        field.name for field in fields(IndexRecord)
    }
    Draft7Validator.check_schema(record_schema)
    validator = Draft7Validator(record_schema, format_checker=Draft7Validator.FORMAT_CHECKER)
    record = asdict(IndexRecord(
        region="PENINSULAR",
        item="switchgears_above_1kv",
        item_label="Switchgears above 1 kV",
        date="2026-10-01",
        index_value=103.2,
        retrieved_at="2026-12-14T04:00:00Z",
    ))
    assert record["record_id"] == "MY|PENINSULAR|switchgears_above_1kv|2026-10"
    assert record["source_url"] == SOURCE_URLS["bci_mechelec_peninsular"]
    validator.validate(record)
    assert not validator.is_valid({**record, "index_value": None})
    assert not validator.is_valid({**record, "revision_detected": None})
    assert not validator.is_valid({**record, "date": "2026-10-02"})
    overview = schema["views"]["overview"]
    assert overview["display"]["component"] == "table"
    assert overview["transformation"]["fields"] == [
        "region", "item_label", "date", "index_value", "mom_change_pct",
        "yoy_change_pct", "revision_detected",
    ]


@pytest.mark.parametrize(
    ("name", "header", "region_counts", "row_count", "digest"),
    [
        (
            "peninsular_sample.csv", ["date", "item", "index"], {}, 1334,
            "7578acdef80d79aafe1cb254564d321753f4c0eb3bb273a0e68f5138cef9000a",
        ),
        (
            "sabah_sarawak_sample.csv", ["date", "item", "region", "index"],
            {"Sabah": 828, "Sarawak": 828, "Sabah & Sarawak": 506}, 2162,
            "575c415243c5c428455441e4b90b342f44ceb048668c3719a6e9fb3269340514",
        ),
    ],
)
def test_raw_fixture(name, header, region_counts, row_count, digest):
    path = FIXTURES / name
    assert sha256(path.read_bytes()).hexdigest() == digest
    with path.open(encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        assert reader.fieldnames == header
        rows = list(reader)

    items = sorted({row["item"] for row in rows})
    regions = Counter(row["region"] for row in rows if "region" in row)
    dates = {date.fromisoformat(row["date"]) for row in rows}
    empty_cells = {
        column: sum(not (row[column] or "").strip() for row in rows) for column in header
    }
    print(f"\n{name} ({len(rows)} rows)")
    print(f"  header: {','.join(header)}")
    print(f"  unique items ({len(items)}): {', '.join(items)}")
    print(f"  unique regions: {', '.join(sorted(regions)) or '(column absent; Peninsular Malaysia)'}")
    print(f"  region row counts: {dict(regions)}")
    print(f"  months: {min(dates):%Y-%m} to {max(dates):%Y-%m}")
    print(f"  reaches 2026-11: {max(dates) >= date(2026, 11, 1)}")
    print(f"  empty cells: {empty_cells}")

    assert len(rows) == row_count
    assert len(items) == 29
    assert regions == region_counts
    assert (min(dates), max(dates)) == (date(2023, 1, 1), date(2026, 10, 1))
    assert all(month.day == 1 for month in dates)
    assert not any(empty_cells.values())
    assert all(None not in row and isfinite(float(row["index"])) for row in rows)
    assert len({(row["date"], row["item"], row.get("region")) for row in rows}) == row_count
