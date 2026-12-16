# Actor output schema

The default Apify dataset contains normalized monthly OpenDOSM records. Each record contains all 19 keys in the [dataset schema](../.actor/dataset_schema.json). Five fields can contain JSON `null`.

| Field | JSON type | Unit or format | Meaning and nullability |
| --- | --- | --- | --- |
| `record_id` | string | `MY\|REGION\|item\|YYYY-MM` | Stable ID for a region, item and observation month. The same observation retains its ID after revision. |
| `country` | string | ISO 3166-1 alpha-2 | Always `MY`. |
| `region` | string | region code | `PENINSULAR`, `SABAH`, `SARAWAK` or `SABAH_SARAWAK`. |
| `item` | string | OpenDOSM item code | Equipment or material specification, such as `busduct`. |
| `item_label` | string | label | Readable item name. Future unmapped codes are converted to title case. |
| `date` | string | `YYYY-MM-01` | First day of the observation month. |
| `index_value` | number | index points | Published unit price index on the January 2023 = 100 scale. |
| `base_period` | string | `YYYY-MM` | Always `2023-01`. |
| `mom_change_pct` | number or null | percent | Change from 1 calendar month earlier. Null if the comparison is unavailable or metrics are disabled. |
| `yoy_change_pct` | number or null | percent | Change from 12 calendar months earlier. Same null conditions as MoM. |
| `six_month_change_pct` | number or null | percent | Change from 6 calendar months earlier. Same null conditions as MoM. |
| `revision_detected` | boolean | flag | True if the value differs from the saved observation by more than `1e-6` index points. |
| `previous_published_value` | number or null | index points | Saved value for the same observation. Null unless a revision was detected, including when the snapshot comparison found no change. |
| `revision_delta` | number or null | index points | Current value minus the saved value, rounded to four decimal places. Null unless a revision was detected. |
| `revision_check_applied` | boolean | flag | True when a comparable snapshot value was checked and the run reported no snapshot issue. A write failure can clear this flag even if the earlier comparison populated the revision fields. |
| `source_agency` | string | publisher name | Always `Department of Statistics Malaysia`. |
| `source_dataset` | string | OpenDOSM catalogue ID | `bci_mechelec_peninsular` or `bci_mechelec_sabah_sarawak`. |
| `source_url` | string | URL | Direct URL of the official CSV. |
| `retrieved_at` | string | RFC 3339, UTC | Timestamp for the source fetch. |

Each percentage is `(current - prior) / prior × 100`, rounded to two decimal places. The prior value must come from the exact comparison month of the same source, region and item and be greater than zero. A missing month, a zero comparison index or disabled metrics results in `null`. A valid unchanged comparison returns `0.0`.

## RUN_SUMMARY

Read `RUN_SUMMARY` as JSON from the run's default key-value store at `GET /v2/key-value-stores/{defaultKeyValueStoreId}/records/RUN_SUMMARY`. The Actor output schema exposes this URL as `run_summary` and the dataset items URL as `results`.

| Key | JSON type | Meaning |
| --- | --- | --- |
| `run_mode` | string | Effective run mode. |
| `source_rows` | object of integers | Number of validated rows per requested dataset before filtering. A failed source contributes zero rows. |
| `source_errors` | object of strings | Error message by failed dataset. Empty when all requested sources succeed. |
| `records_output` | integer | Number of distinct records selected and written to the default dataset. May be zero. |
| `revision_checks_applied` | integer | Number of output records with `revision_check_applied: true`. |
| `revisions_detected` | integer | Number of output records with `revision_detected: true`. |
| `snapshot_updated` | boolean | Whether the initial named snapshot write succeeded. A later charge-confirmation write can still fail. |
| `snapshot_issue` | string or null | Missing store name or storage access, read, validation or write issue. Null when no such issue was reported. |
| `charge_events_attempted` | integer | Number of `index-record` events submitted for charging. |
| `charge_events_confirmed` | integer | Number of events acknowledged by Apify. |
| `charge_issue` | string or null | Unknown API outcome or partial confirmation. Null when no charge issue was reported. |

A successful Apify run can have source errors and partial or empty data. Check `source_errors` for full coverage and `snapshot_updated` for a refreshed baseline. The named store contains `SNAPSHOT_LEDGER` and `CHARGE_INTENTS`, while the default run store contains `RUN_SUMMARY`.
