# Coverage and limitations

**Index ≠ supplier quote.** DOSM publishes relative unit price indices on a January 2023 = 100 scale. Use them to track movement in official series. Obtain supplier quotes separately for MYR prices, purchase orders, tenders and project budgets.

- **Revision window.** DOSM may revise the most recent 12 months in later releases. This Actor compares the current value with the last stored value for the same observation. A first run establishes a baseline. Releases between runs can go unseen, and the snapshot is not a full vintage archive.
- **Specifications under review.** DOSM notes that some indices can stay flat for several consecutive months during specification review, including busducts, hermetically sealed transformers, generators, air-conditioning systems and pumpsets. A flat line alone cannot establish that prices remained unchanged.
- **Geographic coverage.** The Actor preserves the official Peninsular, Sabah, Sarawak and joint Sabah & Sarawak series. It does not aggregate them into a national index. OpenDOSM does not publish aggregation weights for constructing a national index from these files.
- **Monthly cadence.** Observation dates represent months. To monitor changes, schedule runs after the DOSM release and use the run summary to check for incomplete data. There is no real-time price feed or built-in push notification.
- **Source failures.** If only one of the requested sources fails validation or download, the Actor can still return records from the other source. Any requested source failure prevents a snapshot refresh and new custom record charges for that run. Check the [run summary](output-schema.md#run_summary) before treating the result as complete.

See the methodology and caveats for [Peninsular Malaysia](https://open.dosm.gov.my/data-catalogue/bci_mechelec_peninsular) and [Sabah & Sarawak](https://open.dosm.gov.my/data-catalogue/bci_mechelec_sabah_sarawak).
