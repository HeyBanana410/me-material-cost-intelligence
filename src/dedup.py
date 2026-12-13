"""Named Key-Value Store deduplication with a bounded FIFO key index."""
import json
import hashlib

MAX_KEYS = 50_000
INDEX_KEY = "__dedup_index__"
FINGERPRINTS_KEY = "seen_fingerprints.json"


class Deduplicator:
    def __init__(self, store, enabled: bool = True, limit: int = MAX_KEYS):
        self.store, self.enabled, self.limit = store, enabled, limit

    async def seen_or_remember(self, record_id: str) -> bool:
        if not self.enabled:
            return False
        key = f"item:{record_id}"
        if await self.store.get_value(key) is not None:
            return True
        await self.store.set_value(key, True)
        raw = await self.store.get_value(INDEX_KEY)
        index = json.loads(raw) if raw else []
        index.append(record_id)
        while len(index) > self.limit:
            oldest = index.pop(0)
            await self.store.delete_value(f"item:{oldest}")
        await self.store.set_value(INDEX_KEY, json.dumps(index))
        return False


class FingerprintDeduplicator:
    """Bounded product/record state fingerprints for an optional named store."""
    def __init__(self, store, fingerprints=None, limit: int = MAX_KEYS):
        self.store = store
        self.fingerprints = list(dict.fromkeys(x for x in (fingerprints or []) if isinstance(x, str)))
        self.limit = limit

    @staticmethod
    def fingerprint(item: dict) -> str:
        value = [item.get("record_id"), item.get("title"), item.get("body")]
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def seen(self, item: dict) -> bool:
        return self.fingerprint(item) in self.fingerprints

    async def remember_many(self, items: list[dict]) -> None:
        for item in items:
            fingerprint = self.fingerprint(item)
            if fingerprint in self.fingerprints:
                self.fingerprints.remove(fingerprint)
            self.fingerprints.append(fingerprint)
        self.fingerprints = self.fingerprints[-self.limit:] if self.limit > 0 else []
        await self.store.set_value(FINGERPRINTS_KEY, self.fingerprints)
