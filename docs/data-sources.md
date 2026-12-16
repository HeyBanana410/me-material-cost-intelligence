# OpenDOSM data sources

The Department of Statistics Malaysia (DOSM) publishes both datasets through OpenDOSM. They track unit price indices for specified mechanical and electrical components used in building works.

| Dataset | Official series | Download |
| --- | --- | --- |
| [`bci_mechelec_peninsular`](https://open.dosm.gov.my/data-catalogue/bci_mechelec_peninsular) | Peninsular Malaysia | [CSV](https://storage.dosm.gov.my/bci/bci_mechelec_peninsular.csv) |
| [`bci_mechelec_sabah_sarawak`](https://open.dosm.gov.my/data-catalogue/bci_mechelec_sabah_sarawak) | Sabah, Sarawak and the joint Sabah & Sarawak series. DOSM reports air-conditioning systems and pumpsets jointly. | [CSV](https://storage.dosm.gov.my/bci/bci_mechelec_sabah_sarawak.csv) |

The series start in January 2023 with a common base of **2023-01 = 100**. DOSM updates the source monthly as part of its Building Materials Cost Index publications. Check each catalogue's next-update date before setting your schedule. The Actor fetches the latest CSV for each requested source on every run. The `date` field represents the observation month, and `retrieved_at` records the download time.

The December 2026 repository fixtures contain 1,334 Peninsular observations and 2,162 Sabah and Sarawak observations for January 2023 through October 2026. They cover 29 distinct item codes and 76 official region/item series. Live coverage can change as DOSM publishes updates.

## Licence and attribution

DOSM makes the OpenDOSM data available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). When sharing the data or derived outputs, credit the Department of Statistics Malaysia, link to the relevant catalogue and licence, and identify changes such as record normalization and calculation of percentage changes.

Example attribution for a report using both datasets:

> Source: Department of Statistics Malaysia (DOSM), OpenDOSM [Peninsular Malaysia M&E Unit Price Index](https://open.dosm.gov.my/data-catalogue/bci_mechelec_peninsular) and [Sabah & Sarawak M&E Unit Price Index](https://open.dosm.gov.my/data-catalogue/bci_mechelec_sabah_sarawak), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Records were normalized and percentage changes were calculated from the published indices.

The Actor's code is open source under the [MIT License](../LICENSE).
