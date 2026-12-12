# CostLeak

Local, open-source financial intelligence and cost leakage screening.

CostLeak helps analysts identify records worth investigating, compare supplier prices, examine quantity anomalies and recurring expenditure, and document review decisions. It targets waste reduction, not workforce reduction.

## Quick start

Requires Python 3.12, Node.js compatible with the frontend lockfile, and npm. From the repository root:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cd frontend && npm ci && cd ..
python scripts/start.py
```

Open http://127.0.0.1:5173. Use Run demo or upload CSV, XLSX or Parquet. Confirm column mappings and currency. Full transaction analysis requires the complete schema; partial datasets use adaptive screening and available charts. See [limitations](docs/limitations.md).

## Features

- Financial summaries by currency, supplier and product; date trends when available.
- Full-schema duplicate, price, quantity and recurring expense detection.
- Adaptive independent price, quantity and repeated-reference screening.
- Evidence records, investigations, recovery tracking and reports.
- React/TypeScript dashboard, dark and light themes, FastAPI and Polars.

## Verified development results

505 Python tests passed in 12.91 seconds on the developer's Mac. A historical core-engine benchmark processed one million synthetic transactions in 92.32 seconds (not an upload or browser benchmark). See [benchmarks](docs/benchmarks.md).

## Documentation

[Architecture](docs/architecture.md) · [Installation](docs/installation.md) · [Methodology](docs/financial_methodology.md) · [Limitations](docs/limitations.md) · [Contributing](CONTRIBUTING.md)

## License

Apache License 2.0. Findings are review candidates, not proof of fraud or recovered cash. Keep sensitive data local.

## Packaged application (release candidate)

```bash
pip install costleak==0.8.0rc2
costleak launch
```

The wheel includes the compiled dashboard and synthetic demo. Local port 8000 must be free. Node.js is needed only to rebuild the frontend.
