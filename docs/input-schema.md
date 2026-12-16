# Actor input schema

All nine fields are optional. Send `{}` to fetch the latest available observation for each official region and item. The [machine-readable input schema](../.actor/input_schema.json) drives Apify Console validation.

| Field | JSON type | Default | Accepted values and behavior |
| --- | --- | --- | --- |
| `run_mode` | string | `"latest"` | `latest`, `history`, `changes`. `latest` returns one observation per selected region and item. `history` returns all observations in the date window. `changes` applies the revision and threshold rules below. |
| `geography` | string | `"all"` | `all`, `peninsular`, `sabah`, `sarawak`, `sabah_sarawak`. The last option selects only the official joint series. |
| `items` | array of strings | `[]` | Unique OpenDOSM item codes such as `busduct` or `switchgears_above_1kv`. Codes must match `^[a-z0-9]+(?:_[a-z0-9]+)*$`. Empty selects all items. Codes absent from the selected geography produce no matches. See the [source catalogues](data-sources.md) for item codes. |
| `date_from` | string | omitted | Inclusive lower bound in `YYYY-MM` format with a month from `01` through `12`. Applies to `history` and `changes`. Omit for no lower bound. |
| `date_to` | string | omitted | Inclusive upper bound in the same format. Applies to `history` and `changes`. Omit for no upper bound. If supplied together, use `date_from <= date_to`. Reversed bounds select zero rows. |
| `include_metrics` | boolean | `true` | Include MoM, YoY and six-month percentage changes. With `false`, all three output fields are `null`. `changes` still computes the comparison metrics internally to select rows. |
| `detect_revisions` | boolean | `true` | Compare values against an accessible prior snapshot. `false` disables comparisons while allowing the snapshot and charging ledger to update when storage is usable and all requested sources succeed. |
| `change_threshold_pct` | number | omitted | Minimum absolute MoM or YoY percent change in `changes` mode. Use any non-negative number. At `0`, a numeric zero qualifies. Omitting it selects nonzero MoM changes and revisions. |
| `snapshotStoreName` | string | `""` | Name of an Apify key-value store with read and write access. The Actor trims surrounding whitespace. An empty name disables persistent snapshots and the event ledger. Reuse a stable name under the same account. |

## Filtering and snapshots

- `latest` ignores date bounds and the change threshold. Series can have different latest observation months.
- `changes` selects a detected revision even when it falls below the percentage threshold or has no comparison metrics. Six-month change is available in output for context.
- Date, item and change filters apply to output. Metrics use the complete fetched series, so a comparison month may be outside the selected window. The snapshot stores all observations fetched from the requested sources after a clean fetch.
- A first run with an accessible named store creates the baseline for subsequent comparisons. Limited-permission runs can use storage created by the same Actor. The current input is a text field, so typing an existing name grants no extra storage scope. Check `snapshot_issue` and `snapshot_updated` in [RUN_SUMMARY](output-schema.md#run_summary). [Apify Actor permissions](https://docs.apify.com/actors/development/permissions)
