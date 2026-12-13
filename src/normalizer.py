"""Validate official CSV data and convert it to the dataset contract."""

import csv
import re
from datetime import date, datetime, timezone
from io import StringIO
from math import isfinite

from .models import IndexRecord, Region, SourceDataset

ITEM_LABELS = {
    "busduct": "Busduct",
    "cables_conduit": "Conduit Cables",
    "cables_tray_120mm_above": "Tray Cables (120mm & Above)",
    "cables_tray_below_120mm": "Tray Cables (Below 120mm)",
    "cables_trunking": "Trunking Cables",
    "cables_underground_120mm_above": "Underground Cables (120mm & Above)",
    "cables_underground_below_120mm": "Underground Cables (Below 120mm)",
    "chiller_air_cooled": "Air-Cooled Chiller",
    "chiller_water_cooled": "Water-Cooled Chiller",
    "distribution_boards": "Distribution Boards",
    "earthing_distribution_boards": "Distribution Board Earthing",
    "earthing_switchgears": "Switchgear Earthing",
    "generator_500kva_below": "Generator (500 kVA & Below)",
    "generator_above_500kva": "Generator (Above 500 kVA)",
    "lightning_protection": "Lightning Protection",
    "lv_switchboards_600a_above": "LV Switchboards (600 A & Above)",
    "lv_switchboards_below_600a": "LV Switchboards (Below 600 A)",
    "package_air_cooled": "Air-Cooled Package Unit",
    "package_water_cooled": "Water-Cooled Package Unit",
    "pump_chilled_water": "Chilled Water Pump",
    "pump_condenser_water": "Condenser Water Pump",
    "pump_hose_reel": "Hose Reel Pump",
    "split_ceiling_cassette": "Ceiling Cassette Split Unit",
    "split_wall_mounted": "Wall-Mounted Split Unit",
    "switchgears_above_1kv": "Switchgears (Above 1kV)",
    "transformer_cast_resin": "Cast Resin Transformer",
    "transformer_hermetically_sealed": "Hermetically Sealed Transformer",
    "vrv_indoor": "VRV Indoor Unit",
    "vrv_outdoor": "VRV Outdoor Unit",
}

REGION_CODES: dict[str, Region] = {
    "Peninsular": "PENINSULAR",
    "Sabah": "SABAH",
    "Sarawak": "SARAWAK",
    "Sabah & Sarawak": "SABAH_SARAWAK",
}
ITEM_CODE = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")
OBSERVATION_DATE = re.compile(r"[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?")


class CSVValidationError(ValueError):
    """A source CSV failed validation and cannot update the snapshot."""


def normalize_csv(content: str, source_dataset: SourceDataset, retrieved_at: str) -> list[IndexRecord]:
    peninsular = source_dataset == "bci_mechelec_peninsular"
    required = {"date", "item", "index"} if peninsular else {"date", "item", "region", "index"}
    reader = csv.DictReader(StringIO(content.removeprefix("\ufeff"), newline=""), strict=True)
    records = []
    record_ids = set()
    try:
        columns = reader.fieldnames or []
        if not required.issubset(columns) or len(columns) != len(set(columns)):
            raise ValueError(f"expected distinct columns including {', '.join(sorted(required))}")

        for row in reader:
            if None in row or any(row[column] is None for column in columns):
                raise ValueError("row does not match the CSV header")
            source_region = "Peninsular" if peninsular else row["region"]
            if source_region not in REGION_CODES or (not peninsular and source_region == "Peninsular"):
                raise ValueError(f"invalid region {source_region!r}")

            item = row["item"]
            if not ITEM_CODE.fullmatch(item):
                raise ValueError(f"invalid item code {item!r}")
            observation = row["date"].strip()
            if not OBSERVATION_DATE.fullmatch(observation):
                raise ValueError(f"invalid date {observation!r}")
            try:
                month = date.fromisoformat(observation if len(observation) == 10 else observation + "-01")
            except ValueError as error:
                raise ValueError(f"invalid date {observation!r}") from error

            raw_index = row["index"].strip()
            try:
                index_value = float(raw_index)
            except ValueError as error:
                raise ValueError(f"invalid index_value {raw_index!r}") from error
            if not isfinite(index_value) or index_value < 0:
                raise ValueError(f"invalid index_value {raw_index!r}")

            record = IndexRecord(
                region=REGION_CODES[source_region], item=item,
                item_label=ITEM_LABELS.get(item, item.replace("_", " ").title()),
                date=month.replace(day=1).isoformat(), index_value=index_value, retrieved_at=retrieved_at,
            )
            if record.record_id in record_ids:
                raise ValueError(f"duplicate record_id {record.record_id}")
            records.append(record)
            record_ids.add(record.record_id)

        if not records:
            raise ValueError("no data rows")
    except (csv.Error, ValueError) as error:
        raise CSVValidationError(f"{source_dataset}, line {max(reader.line_num, 1)}: {error}") from error
    return records


def normalize_record(item: dict, source_url: str) -> dict:
    """Normalize the inherited JSONPlaceholder template record."""
    record_id = str(item.get("id", "")).strip()
    title = " ".join(str(item.get("title", "")).split())
    body = " ".join(str(item.get("body", "")).split())
    if not record_id or not title:
        raise ValueError("source record requires an id and title")
    return {"record_id": record_id, "title": title, "body": body,
            "source_url": f"{source_url.rstrip('/')}/{record_id}",
            "fetched_at": datetime.now(timezone.utc).isoformat()}
