"""Calendar-month changes within each official index series."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace

from .models import IndexRecord, Region, SourceDataset


def _month_number(month: str) -> int:
    return int(month[:4]) * 12 + int(month[5:7]) - 1


def _change(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None or previous <= 0:
        return None
    return round(((current - previous) / previous) * 100, 2)


def calculate_metrics(records: Iterable[IndexRecord]) -> list[IndexRecord]:
    series: dict[tuple[Region, str, SourceDataset], list[IndexRecord]] = defaultdict(list)
    for record in records:
        series[record.region, record.item, record.source_dataset].append(record)

    result = []
    for rows in series.values():
        months = {_month_number(row.date): row.index_value for row in rows}
        for row in sorted(rows, key=lambda record: record.date):
            month = _month_number(row.date)
            enriched = replace(
                row,
                mom_change_pct=_change(row.index_value, months.get(month - 1)),
                six_month_change_pct=_change(row.index_value, months.get(month - 6)),
                yoy_change_pct=_change(row.index_value, months.get(month - 12)),
            )
            result.append(enriched)
    return result
