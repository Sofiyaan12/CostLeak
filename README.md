# CostLeak

Open-source, local-first financial intelligence and cost leakage screening.

CostLeak helps organizations and financial analysts identify potentially
avoidable expenditure, investigate unusual transactions, compare supplier
prices and understand spending patterns.

Built by Mohammed Sofiyaan.

## Installation

**Docker Edition 1.1.0 is in development.** See the [graphical setup and backup guide](docs/docker.md). Images and installers are unpublished. The current pip release remains available below.

CostLeak 1.0.1 fixes Windows startup after a successful pip install.
Windows uses native access control lists for the workspace. macOS and
Linux use private directories owned by the current user.

Requires Python 3.12 or later.

```sh
python -m pip install --upgrade costleak==1.0.1
python -m costleak.cli launch
```

The dashboard opens locally in your browser at
http://127.0.0.1:8000/welcome.

The `costleak launch` command is equivalent. For Anaconda, activate the
intended environment before installing and launching. See the
[installation guide](docs/installation.md) for workspace requirements.

No cloud account or Node.js installation is required when using
the precompiled wheel.

## Features

- Duplicate payment screening.
- Supplier price and overpayment analysis.
- Quantity anomaly detection.
- Recurring expenditure analysis.
- Persistent financial warehouse.
- Exploratory machine learning and spending forecasts.
- Financial reconciliation and currency-aware reporting.
- Evidence generation and verification.
- Investigation and recovery tracking.
- Financial reports and audit history.
- CSV, XLSX and Parquet ingestion.
- Adaptive analysis and column mapping.
- Responsive dark-mode dashboard.
- Local-only application launcher.

## Verified performance

Version 1.0.0 development validation on an Apple M3 MacBook Air:

| Benchmark | Result |
|---|---:|
| Python regression tests | 658 passed |
| Frontend precision tests | 2 passed |
| Responsive layout checks | 36 passed |
| Source and packaged route checks | 39 passed |
| Local launcher security checks | 24 passed |
| Negative packaging checks | 5 passed |
| Full-engine analysis, 1 million synthetic transactions | 74.14 seconds |
| Reference screening, 1 million synthetic records | 0.597 seconds average |
| Reference screening, 2 million synthetic records | 1.195 seconds |

Reference screening benchmarks are not equivalent to full-engine
financial analysis. Results depend on hardware, dataset characteristics
and workload.

## Technology

Python, FastAPI, Polars, DuckDB, React, TypeScript and Vite.

## Privacy and security

The default launcher binds to the local loopback interface.
Do not expose the unauthenticated local dashboard to the internet.
Local-only access is not equivalent to operating-system user isolation.

## Limitations

CostLeak identifies review candidates, not confirmed fraud or
guaranteed financial savings. Forecasts and anomaly scores require
human interpretation. Synthetic benchmark results do not establish
production accuracy.

## Documentation

- [Architecture](docs/architecture.md)
- [Installation](docs/installation.md)
- [Financial methodology](docs/financial_methodology.md)
- [Limitations](docs/limitations.md)
- [Operations](OPERATIONS.md)
- [Financial intelligence suite](SUITE.md)
- [Chicago payments case study](docs/chicago/README.md)

## Developer

Mohammed Sofiyaan

GitHub: https://github.com/Sofiyaan12

## License

Apache License 2.0.
