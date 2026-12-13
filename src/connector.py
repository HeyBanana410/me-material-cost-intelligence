"""Fetch and validate each requested OpenDOSM source independently."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx

from .client import AsyncRetryClient
from .models import IndexRecord, SOURCE_URLS, SourceDataset
from .normalizer import CSVValidationError, normalize_csv


@dataclass
class SourceResult:
    records: list[IndexRecord] = field(default_factory=list)
    error: str | None = None


async def _fetch_source(client: AsyncRetryClient, dataset: SourceDataset) -> SourceResult:
    try:
        content = await client.get_text(SOURCE_URLS[dataset])
        retrieved_at = datetime.now(timezone.utc).isoformat()
        return SourceResult(records=normalize_csv(content, dataset, retrieved_at))
    except (httpx.HTTPError, UnicodeError, CSVValidationError) as error:
        return SourceResult(error=f"{type(error).__name__}: {error}")


async def fetch_sources(geography: str = "all") -> dict[SourceDataset, SourceResult]:
    if geography == "all":
        datasets = list(SOURCE_URLS)
    elif geography == "peninsular":
        datasets = ["bci_mechelec_peninsular"]
    else:
        datasets = ["bci_mechelec_sabah_sarawak"]
    async with AsyncRetryClient() as client:
        results = await asyncio.gather(*(_fetch_source(client, dataset) for dataset in datasets))
    return dict(zip(datasets, results, strict=True))
