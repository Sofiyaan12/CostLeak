# CostLeak Benchmark 004

Date: 2026-12-12

## Hardware

- Apple MacBook Air M3
- 8 GB unified memory
- ARM64
- Python 3.12.13
- Polars 2.2.0

## Dataset

- Type: Synthetic
- Total transactions: 10,600
- Background transactions: 10,000
- Recurring subscriptions: 50
- Recurring payments: 600
- Redundancy candidate pairs: 10

## Methodology

- Chronological transaction grouping
- Monthly billing interval analysis
- Median payment amount analysis
- Minimum recurring payments: 6
- Billing interval: 26-35 days
- Amount tolerance: 10%
- Department and category comparison
- Overlapping billing period validation
- Duplicate payment exclusion
- Currency-specific financial aggregation
- Deduplicated review exposure

## Performance

- Detection time: 0.074926 seconds
- Throughput: 141,472 records/second

## Recurring Subscription Detection

- True positives: 50
- False positives: 0
- False negatives: 0
- Precision: 100%
- Recall: 100%
- F1 score: 100%

## Redundancy Candidate Detection

- True positives: 10
- False positives: 0
- False negatives: 0
- Precision: 100%
- Recall: 100%
- F1 score: 100%

## Financial Evaluation

- Actual monthly spend: INR 834,282.00
- Detected monthly spend: INR 834,282.00
- Actual annual spend: INR 10,011,384.00
- Detected annual spend: INR 10,011,384.00
- Actual review exposure: INR 1,001,388.00
- Detected review exposure: INR 1,001,388.00
- Absolute exposure error: INR 0.00
- Exposure estimation error: 0.00%

## Automated Testing

- Recurring expense tests: 31 passed
- Complete project test suite: 105 passed
- Total execution time: 1.06 seconds
- Failed tests: 0

## Limitations

- Controlled synthetic dataset
- Single execution benchmark
- Fixed monthly billing amounts
- Consistent monthly payment dates
- Missing billing months can prevent detection
- Quarterly and annual billing not supported
- Explicit service classification required
- Pairwise comparisons may have quadratic complexity
- Peak process memory not measured
- No subscription usage or contract analysis
- Annualized expenditure assumes continued billing
- Redundancy candidates require human verification
- Review exposure is not confirmed savings
- Real-world accuracy not established
