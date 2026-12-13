# M&E Material Cost Intelligence — Malaysia Official Index Monitor

Apify Actor identifier: `lingfong/me-material-cost-intelligence`.

The Actor targets the official monthly mechanical and electrical unit price indices published by the Department of Statistics Malaysia (DOSM). Week 1 includes the raw source fixtures, standardized record model, and Apify input and dataset schemas. Actor execution, metric calculations, and snapshot comparison are scheduled for Weeks 2–3.

## Week 1 source verification

Verified on 2026-12-14 (Singapore time). The fixtures are complete, unmodified downloads from the two OpenDOSM CSV URLs. The source data is licensed under CC BY 4.0 and indexed to January 2023 = 100.

| Fixture | CSV columns in order | Rows | Coverage | Empty cells |
| --- | --- | ---: | --- | ---: |
| [Peninsular Malaysia](tests/fixtures/peninsular_sample.csv) | `date,item,index` | 1,334 | 2023-01 through 2026-10 | 0 |
| [Sabah & Sarawak](tests/fixtures/sabah_sarawak_sample.csv) | `date,item,region,index` | 2,162 | 2023-01 through 2026-10 | 0 |

Both datasets contain the same 29 unique item codes. The fixture checks print the complete list for each dataset. Both datasets end in October 2026. [Peninsular catalogue](https://open.dosm.gov.my/data-catalogue/bci_mechelec_peninsular), [Sabah & Sarawak catalogue](https://open.dosm.gov.my/data-catalogue/bci_mechelec_sabah_sarawak).

The Peninsular CSV has a source-wide geography, mapped to `PENINSULAR`. The second CSV contains `Sabah` (828 rows), `Sarawak` (828 rows), and the joint `Sabah & Sarawak` series (506 rows covering air conditioning systems and pumpsets). The joint series maps to `SABAH_SARAWAK`. [OpenDOSM geography definitions](https://open.dosm.gov.my/data-catalogue/bci_mechelec_sabah_sarawak).

## Local verification

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pytest -q -s
```

The dataset stores observation dates as `YYYY-MM-01` and uses `YYYY-MM` in record identifiers and input date filters. Unavailable change metrics and snapshot values are represented as JSON `null`. The inherited cloud automation requires Apify configuration and a runnable Actor.
