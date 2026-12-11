
# CostLeak Benchmark 003

Date: 2026-12-12

## Hardware

- Apple MacBook Air M3
- 8 GB unified memory
- ARM64
- Python 3.12.13
- Polars 2.2.0

## Dataset

- Type: Synthetic
- Transactions: 10,000
- Normal transactions: 9,900
- Injected anomalies: 100
- Statistical groups: 40
- Quantity inflation: 5-10x
- Injected excess expenditure: INR 29,924,699.40

## Methodology

- Median Absolute Deviation (MAD)
- Modified Z-score
- Interquartile Range (IQR)
- Product, department and currency grouping
- Modified Z-score threshold: 3.5
- IQR multiplier: 1.5
- Minimum reference transactions: 30
- Zero-MAD fallback
- Duplicate payment exclusion
- Decimal monetary calculations

## Detection Results

- Detection time: 0.028015 seconds
- Throughput: 356,954 records/second
- True positives: 100
- False positives: 0
- False negatives: 0
- Precision: 100%
- Recall: 100%
- F1 score: 100%

## Financial Evaluation

- Actual injected excess: INR 29,924,699.40
- Estimated excess spend: INR 31,413,671.25
- Absolute aggregate error: INR 1,488,971.85
- Aggregate estimation error: 4.98%
- MAE per injected record: INR 14,906.34
- Estimation direction: Overestimation

## Severity Distribution

- Critical: 76 transactions
- Critical exposure: INR 25,467,706.55
- High: 24 transactions
- High exposure: INR 5,945,964.70

## Limitations

- Controlled synthetic dataset
- Single execution
- Deliberately extreme injected anomalies
- Full-period statistical benchmarks
- Evaluated transactions included in benchmarks
- No seasonal or demand forecasting adjustment
- Original injected purchases selected from
  quantities of at least 50 units
- Peak process memory not measured
- Legitimate bulk purchases may be flagged
- Real-world accuracy not established
- Anomaly exposure is not recoverable savings
