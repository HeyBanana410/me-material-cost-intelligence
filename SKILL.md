---
name: me-material-cost-intelligence
description: Look up official Malaysian mechanical and electrical construction material and equipment unit price indices, report MoM, 6M or YoY changes, or check revisions in DOSM monthly data. Use when the user asks about Malaysian M&E indices or changes to those official series.
---

# M&E Material Cost Intelligence

Use the Apify Actor `lingfong~me-material-cost-intelligence` to retrieve the official OpenDOSM M&E indices. If the account provides an Apify API token, send a JSON POST to `https://api.apify.com/v2/actors/lingfong~me-material-cost-intelligence/run-sync-get-dataset-items?format=json` and authenticate with the `Authorization: Bearer <token>` header. Use the returned dataset rows. Keep the token out of messages and logs.

## Run the Actor

- Default to `run_mode: "latest"` for the most recent available observation in each selected series. Use `history` for an inclusive range specified with `date_from` and `date_to` in `YYYY-MM` format. Use `changes` for revisions and movements that meet the requested threshold.
- Set `geography` and `items` from the user's request. Use `geography: "all"` and `items: []` when the user wants all official series.
- Keep `include_metrics: true` for MoM, 6M and YoY. Read `mom_change_pct`, `six_month_change_pct` and `yoy_change_pct` from the output. A null metric means the matching comparison month or usable base value is unavailable.
- For revision detection across monthly runs, set `detect_revisions: true` and reuse the same non-empty `snapshotStoreName`. The Actor needs permission to read and write that store. A first run establishes the baseline. Check `revision_check_applied` before interpreting `revision_detected`. For confirmed revisions, report the observation month, `previous_published_value`, `index_value` and `revision_delta` in index points.

## Official geography values

| Input | Official coverage |
| --- | --- |
| `peninsular` | Peninsular Malaysia |
| `sabah` | Sabah |
| `sarawak` | Sarawak |
| `sabah_sarawak` | DOSM's joint Sabah & Sarawak series |

`all` returns the available series separately. Item availability varies by geography.

## Official item codes

| Category | Codes |
| --- | --- |
| Busduct and cables | `busduct`, `cables_conduit`, `cables_tray_120mm_above`, `cables_tray_below_120mm`, `cables_trunking`, `cables_underground_120mm_above`, `cables_underground_below_120mm` |
| Electrical distribution and protection | `distribution_boards`, `earthing_distribution_boards`, `earthing_switchgears`, `lightning_protection`, `lv_switchboards_600a_above`, `lv_switchboards_below_600a`, `switchgears_above_1kv`, `transformer_cast_resin`, `transformer_hermetically_sealed` |
| Generators | `generator_500kva_below`, `generator_above_500kva` |
| Air conditioning | `chiller_air_cooled`, `chiller_water_cooled`, `package_air_cooled`, `package_water_cooled`, `split_ceiling_cassette`, `split_wall_mounted`, `vrv_indoor`, `vrv_outdoor` |
| Pumps | `pump_chilled_water`, `pump_condenser_water`, `pump_hose_reel` |

## What to tell the user

- Attribute the data to the Department of Statistics Malaysia (DOSM) via OpenDOSM under CC BY 4.0. Link to the relevant catalogue. [Peninsular dataset](https://open.dosm.gov.my/data-catalogue/bci_mechelec_peninsular) · [Sabah and Sarawak dataset](https://open.dosm.gov.my/data-catalogue/bci_mechelec_sabah_sarawak) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- State **Index ≠ supplier quote** in the user's language. The index measures published statistical changes in unit prices, with January 2023 = 100. Include the observation month and the official geography. Report each geography separately and do not construct a national index without official weights.
