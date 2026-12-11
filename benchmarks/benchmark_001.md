# CostLeak Benchmark 001

Date: 2026-12-12

## Hardware

- Apple MacBook Air M3
- 8 GB unified memory
- ARM64
- Python 3.12.13
- Polars 2.2.0

## Dataset

- Type: Synthetic
- Total transactions: 10,100
- Original transactions: 10,000
- Injected duplicate payments: 100
- Suppliers: 50
- Currency: INR

## Methodology

- Exact duplicate payment detection
- Supplier ID matching
- Invoice ID matching
- Transaction amount matching
- Currency matching
- Paid transaction filtering
- Chronological reference selection
- Decimal financial calculations

## Performance

- Detection time: 0.018856 seconds
- Throughput: 535,633 records/second
- Duplicate groups: 100
- Potential duplicate payments: 100

## Detection Accuracy

- True positives: 100
- False positives: 0
- False negatives: 0
- Precision: 100%
- Recall: 100%
- F1 score: 100%

## Financial Evaluation

- Actual injected leakage: INR 3,097,523.90
- Estimated potential savings: INR 3,097,523.90
- Absolute estimation error: INR 0.00
- Financial estimation error: 0.00%

## Automated Testing

- Duplicate payment tests: 18 passed
- Complete test suite at checkpoint: 28 passed

## Limitations

- Controlled synthetic dataset
- Single execution benchmark
- Exact matching only
- Near-duplicate invoices not supported
- Legitimate installments may be flagged
- Reference transaction selection is heuristic
- Peak process memory not measured
- Human verification required
- Potential savings are not confirmed recovery
- Real-world accuracy not established
