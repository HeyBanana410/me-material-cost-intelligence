# Pricing and charge deduplication

The Actor uses the Apify pay-per-event event `index-record`. The reference rate for the estimates below is **$0.00025 per record ($0.25 per 1,000 records)** in USD. The Store advertises a starting price and the effective rate can vary. Check the live price for your account. [Apify Store](https://apify.com/lingfong/me-material-cost-intelligence)

## When the Actor requests a charge

1. Apply the input filters and keep one output row per `record_id` in the run.
2. With a usable named snapshot store and successful fetches for all requested sources, check the charging journal for each selected `(record_id, index_value)` state. Save an intent for each state the journal has never seen and write the snapshot.
3. After those writes succeed, submit one `index-record` event per new intent to Apify. Mark the events Apify confirms as charged.

A row returned again with the same ID and published index value can still appear in the dataset. It produces no new event when a confirmed or pending intent already exists in the shared store. A revised value can create a new chargeable state, while a reversion to an already journaled value is skipped. The charge key uses the exact normalized numeric value. The revision flag separately uses a tolerance of `1e-6` index points.

With no usable named store or a failure in any requested source, the Actor skips custom `index-record` charge attempts. Empty selections also generate zero events. If a charge outcome is unknown or Apify confirms fewer events than requested, the journal retains the unresolved intents and suppresses automatic retries to reduce duplicate charges. Inspect `charge_events_attempted`, `charge_events_confirmed`, `charge_issue` and `snapshot_issue` in [RUN_SUMMARY](output-schema.md#run_summary).

Use the same named store and run jobs serially. Separate concurrent runs can read the same ledger before either writes its intent, and a new or reset store lacks the earlier charge history. Dataset writes happen after event submission, so a failed output write can follow a confirmed charge.

## Monthly monitoring estimates

| Scenario | New chargeable states | Estimated event charge |
| --- | ---: | ---: |
| Monthly `latest` run with a new observation for each of the 76 fixture series | 76 | $0.019 |
| `changes` run with 10 new qualifying states | 10 | $0.0025 |
| Repeated run with the same selection and states already journaled | 0 | $0.00 |
| First full historical backfill for the 3,496-row fixture | 3,496 | $0.874 |

Multiply the number of newly chargeable states by the applicable event price. The first `changes` run can select prior months that already meet the threshold. Restrict its date window if you want a narrower first pass. Estimates cover the Actor's custom event only. Refer to Apify run usage for the final billed amount.
