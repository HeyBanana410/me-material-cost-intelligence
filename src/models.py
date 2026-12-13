"""The Week 1 data contract for monthly OpenDOSM M&E indices."""

from dataclasses import dataclass, field
from typing import Literal

Region = Literal["PENINSULAR", "SABAH", "SARAWAK", "SABAH_SARAWAK"]
SourceDataset = Literal["bci_mechelec_peninsular", "bci_mechelec_sabah_sarawak"]

SOURCE_URLS: dict[SourceDataset, str] = {
    "bci_mechelec_peninsular": "https://storage.dosm.gov.my/bci/bci_mechelec_peninsular.csv",
    "bci_mechelec_sabah_sarawak": "https://storage.dosm.gov.my/bci/bci_mechelec_sabah_sarawak.csv",
}


@dataclass(frozen=True, kw_only=True)
class IndexRecord:
    """A JSON-ready record with a first-of-month date and RFC 3339 retrieval time."""

    region: Region
    item: str
    item_label: str
    date: str
    index_value: float
    retrieved_at: str
    mom_change_pct: float | None = None
    yoy_change_pct: float | None = None
    six_month_change_pct: float | None = None
    revision_detected: bool = False
    previous_published_value: float | None = None
    revision_delta: float | None = None
    revision_check_applied: bool = False
    record_id: str = field(init=False)
    country: Literal["MY"] = field(init=False, default="MY")
    base_period: Literal["2023-01"] = field(init=False, default="2023-01")
    source_agency: Literal["Department of Statistics Malaysia"] = field(
        init=False, default="Department of Statistics Malaysia"
    )
    source_dataset: SourceDataset = field(init=False)
    source_url: str = field(init=False)

    def __post_init__(self) -> None:
        dataset: SourceDataset = "bci_mechelec_sabah_sarawak"
        if self.region == "PENINSULAR":
            dataset = "bci_mechelec_peninsular"
        object.__setattr__(self, "record_id", f"{self.country}|{self.region}|{self.item}|{self.date[:7]}")
        object.__setattr__(self, "source_dataset", dataset)
        object.__setattr__(self, "source_url", SOURCE_URLS[dataset])
