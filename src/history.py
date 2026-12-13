"""Detect historical revisions and persist two-phase event charges."""

from dataclasses import dataclass, replace
from math import isfinite
from typing import TypedDict

from .models import IndexRecord

SNAPSHOT_LEDGER = "SNAPSHOT_LEDGER"
CHARGE_INTENTS = "CHARGE_INTENTS"
CHARGE_EVENT = "index-record"
VALUE_TOLERANCE = 1e-6


class SnapshotEntry(TypedDict):
    index_value: float
    charged: bool
    updated_at: str


def detect_revisions(records: list[IndexRecord], snapshot: dict[str, SnapshotEntry]) -> list[IndexRecord]:
    result = []
    for record in records:
        entry = snapshot.get(record.record_id)
        if entry is None:
            result.append(record)
            continue
        previous = entry["index_value"]
        delta = record.index_value - previous
        revised = abs(delta) > VALUE_TOLERANCE
        result.append(replace(
            record,
            revision_check_applied=True,
            revision_detected=revised,
            previous_published_value=previous if revised else None,
            revision_delta=round(delta, 4) if revised else None,
        ))
    return result


def _snapshot_entries(value: object) -> dict[str, SnapshotEntry]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{SNAPSHOT_LEDGER} must be an object")
    entries: dict[str, SnapshotEntry] = {}
    for record_id, entry in value.items():
        if not isinstance(record_id, str) or not isinstance(entry, dict):
            raise ValueError(f"Invalid {SNAPSHOT_LEDGER} entry {record_id!r}")
        index = entry.get("index_value")
        charged = entry.get("charged")
        updated_at = entry.get("updated_at")
        if (type(index) not in (int, float) or not isfinite(index) or index < 0
                or not isinstance(charged, bool) or not isinstance(updated_at, str)):
            raise ValueError(f"Invalid {SNAPSHOT_LEDGER} entry {record_id!r}")
        entries[record_id] = SnapshotEntry(index_value=float(index), charged=charged, updated_at=updated_at)
    return entries


def _charge_intents(value: object) -> dict[str, dict[str, bool]]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{CHARGE_INTENTS} must be an object")
    intents: dict[str, dict[str, bool]] = {}
    for record_id, states in value.items():
        if not isinstance(record_id, str) or not isinstance(states, dict):
            raise ValueError(f"Invalid {CHARGE_INTENTS} entry {record_id!r}")
        for index, confirmed in states.items():
            if not isinstance(index, str) or not isfinite(float(index)) or not isinstance(confirmed, bool):
                raise ValueError(f"Invalid {CHARGE_INTENTS} entry {record_id!r}")
        intents[record_id] = dict(states)
    return intents


def _state_key(index_value: float) -> str:
    return str(index_value or 0.0)


@dataclass
class SnapshotUpdate:
    saved: bool = False
    charge_attempted: int = 0
    charged: int = 0
    charge_issue: str | None = None
    storage_issue: str | None = None


class SnapshotLedger:
    def __init__(self, store, entries: dict[str, SnapshotEntry], intents: dict[str, dict[str, bool]]):
        self.store = store
        self.entries = entries
        self.intents = intents

    @classmethod
    async def load(cls, store) -> "SnapshotLedger":
        entries = _snapshot_entries(await store.get_value(SNAPSHOT_LEDGER))
        intents = _charge_intents(await store.get_value(CHARGE_INTENTS))
        return cls(store, entries, intents)

    def _charge_state(self, record: IndexRecord) -> bool | None:
        # The journal survives index reversions and separates unselected rows from pending charges.
        return self.intents.get(record.record_id, {}).get(_state_key(record.index_value))

    async def update(self, records: list[IndexRecord], selected: list[IndexRecord], actor) -> SnapshotUpdate:
        """Persist complete-source data, then confirm only events acknowledged by Apify."""
        result = SnapshotUpdate()
        intents_changed = False
        for record_id, entry in self.entries.items():
            if entry["charged"]:
                states = self.intents.setdefault(record_id, {})
                index = _state_key(entry["index_value"])
                if not states.get(index):
                    states[index] = True
                    intents_changed = True

        pending: list[IndexRecord] = []
        for record in selected:
            if self._charge_state(record) is None:
                self.intents.setdefault(record.record_id, {})[_state_key(record.index_value)] = False
                pending.append(record)
                intents_changed = True

        entries = dict(self.entries)
        for record in records:
            entries[record.record_id] = SnapshotEntry(
                index_value=record.index_value,
                charged=self._charge_state(record) is True,
                updated_at=record.retrieved_at,
            )
        try:
            if intents_changed:
                await self.store.set_value(CHARGE_INTENTS, self.intents)
            await self.store.set_value(SNAPSHOT_LEDGER, entries)
            result.saved = True
        except Exception as error:
            result.storage_issue = f"Unable to write snapshot KVS ({type(error).__name__}: {error})"
            return result

        if not pending:
            return result

        result.charge_attempted = len(pending)
        try:
            charge = await actor.charge(event_name=CHARGE_EVENT, count=result.charge_attempted)
        except Exception as error:
            result.charge_issue = f"Charge outcome is unknown ({type(error).__name__}: {error})"
            return result

        result.charged = charge.charged_count
        if result.charged < result.charge_attempted:
            result.charge_issue = f"Apify confirmed {result.charged} of {result.charge_attempted} charge events"
        if not result.charged:
            return result

        for record in pending[:result.charged]:
            self.intents[record.record_id][_state_key(record.index_value)] = True
            entries[record.record_id]["charged"] = True
        try:
            await self.store.set_value(CHARGE_INTENTS, self.intents)
            await self.store.set_value(SNAPSHOT_LEDGER, entries)
        except Exception as error:
            result.storage_issue = f"Unable to confirm charges in snapshot KVS ({type(error).__name__}: {error})"
        return result
