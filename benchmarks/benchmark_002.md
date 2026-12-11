
# CostLeak Benchmark 002

Date: 2026-12-12

## Hardware

- Apple MacBook Air M3
- 8 GB unified memory
- Python 3.12.13
- Polars 2.2.0

## Dataset

- Type: Synthetic
- Transactions: 10,000
- Products: 8
- Suppliers: 50
- Injected overpayments: 100
- Injected leakage: INR 1,373,752.97

## Methodology

- Median-based unit price benchmarking
- Product and currency grouping
- Price deviation threshold: 20%
- Minimum reference transactions: 10
- Minimum reference suppliers: 3
- Duplicate payment exclusion
- Decimal monetary calculations

## Results

- Detection time: 0.028617 seconds
- Throughput: 349,445 records/second
- True positives: 100
- False positives: 0
- False negatives: 0
- Precision: 100%
- Recall: 100%
- F1 score: 100%

## Financial Evaluation

- Actual injected leakage: INR 1,373,752.97
- Estimated leakage: INR 1,360,355.87
- Absolute aggregate error: INR 13,397.10
- Aggregate estimation error: 0.98%
- MAE per injected record: INR 1,267.49

## Limitations

- Single execution
- Controlled synthetic dataset
- Large injected price deviations
- Full-period internal price benchmarks
- Evaluated records included in reference prices
- No contractual or external market price validation
- No quantity discount adjustment
- Peak process memory not measured
- Real-world detection accuracy not established
- Estimated opportunities, not recovered money
