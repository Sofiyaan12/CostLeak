# CostLeak Benchmark 005
## Integrated Financial Intelligence Pipeline

Date: 2026-12-12
Environment: Apple MacBook Air M3
Memory: 8 GB unified memory
Architecture: ARM64
Python: 3.12.13
Execution: Local CPU
Paid APIs: None
Model training: None

## 1. Dataset

Dataset: integrated_transactions.csv
Dataset type: Synthetic
Random seed: 46
Total transactions: 10,700
Currency: INR
Suppliers: 100
Departments: 7
Categories: 47

Total expenditure: INR 450,315,777.26

## 2. Detection Results

| Detector | TP | FP | FN |
|---|---:|---:|---:|
| Duplicate payments | 100 | 0 | 0 |
| Supplier overpayments | 100 | 0 | 0 |
| Quantity anomalies | 100 | 0 | 0 |
| Recurring redundancy | 10 | 0 | 0 |
| Total | 310 | 0 | 0 |

Synthetic fixture precision: 100%
Synthetic fixture recall: 100%
Synthetic fixture F1 score: 100%

These results apply only to the controlled
synthetic benchmark and must not be interpreted
as real-world detection accuracy.

## 3. Financial Reconciliation

| Metric | Amount (INR) |
|---|---:|
| Raw historical exposure | 81,267,087.35 |
| Overlap adjustment | 10,817,139.04 |
| Reconciled historical exposure | 70,449,948.31 |
| Injected historical ground truth | 69,012,821.36 |
| Absolute estimation error | 1,437,126.95 |
| Prospective annualized exposure | 1,001,388.00 |

Overlapping transactions: 20
Unique historical affected transactions: 280

Aggregate error before reconciliation: 17.76%
Aggregate error after reconciliation: 2.08%
Relative reduction in aggregate error: 88.27%

Historical and prospective exposure are reported
separately to avoid misleading savings claims.

## 4. Performance

| Operation | Observed execution time |
|---|---:|
| Integrated detector execution, run 1 | 0.197335s |
| Integrated detector execution, run 2 | 0.248396s |
| Investigation registry generation | 0.019019s |
| SQLite case import | 0.035234s |
| Human review demonstration | 0.008098s |
| Financial recovery demonstration | 0.013731s |
| Audit lifecycle demonstration | 0.008299s |
| Dedicated investigation tests | 0.91s |
| End-to-end integration tests | 1.86s |
| Complete automated test suite | 2.75s |

Integrated detector throughput:

- Run 1: approximately 54,223 transactions/second
- Run 2: approximately 43,076 transactions/second

These are observed local execution times from
individual development runs, not statistically
controlled performance guarantees.

Detector timing excludes file loading and report
writing. Demonstration timings cover different
workloads and must not be added together as an
end-to-end production latency measurement.

## 5. Evidence and Investigation

Evidence records: 310
Source transaction references: 640
Investigation cases: 290
Historical cases: 280
Prospective cases: 10
Finding links: 310
Evidence links: 310

Dataset fingerprint algorithm: SHA-256
Evidence fingerprint algorithm: SHA-256
Audit fingerprint algorithm: SHA-256

## 6. Human Review

Verified lifecycle:

- Pending
- Under review
- Confirmed or rejected
- Resolved following full historical recovery

Rejected cases are terminal.

Confirmation requires human review and a
documented reason.

Estimated exposure is not automatically treated
as confirmed financial leakage.

## 7. Financial Recovery Demonstration

Simulated confirmed amount: INR 7,612,704.00
Simulated partial recovery: INR 3,000,000.00
Outstanding balance: INR 4,612,704.00
Partial recovery rate: 39.41%

Simulated full recovery: INR 7,612,704.00
Final outstanding balance: INR 0.00
Final recovery rate: 100%
Recovery events: 2
Final status: Resolved

Actual real-world recovered funds: INR 0.00

## 8. Audit and Transaction Integrity

Verified:

- Hash-linked review and recovery events
- Historical checkpoint verification
- Audit payload modification detection
- Source event modification detection
- Missing audit event detection
- Persistent audit history
- Atomic review rollback
- Atomic recovery rollback
- Atomic resolution rollback
- Duplicate recovery reference prevention
- Recovery ledger reconciliation

Hash chains provide tamper evidence against
trusted checkpoints, not tamper prevention.

## 9. Automated Testing

Previously existing tests: 213
Investigation and storage tests: 77
End-to-end integration tests: 31

Total passing tests: 321
Failed tests: 0

Latest complete test suite execution: 2.75s

## 10. Known Limitations

- Controlled synthetic benchmark only.
- No independent real-world validation.
- No authenticated reviewer identities.
- No independent bank receipt verification.
- Recovery reversals and write-offs unsupported.
- Cross-dataset recovery deduplication incomplete.
- Concurrent database workloads not benchmarked.
- Trusted audit checkpoints require independent
  storage.
- Hash chains do not cover every database change.
- Large-scale memory and throughput benchmarks
  remain pending.
- Financial exposure estimates require human
  verification before operational decisions.

## 11. Conclusion

CostLeak successfully integrates financial
detection, reconciliation, analytics, evidence,
human review, persistent investigations,
recovery accounting and tamper-evident audit
history into a local financial intelligence
pipeline.

The benchmark demonstrates functional correctness
on a controlled synthetic dataset, not guaranteed
production performance or realized savings.
