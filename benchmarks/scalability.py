import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime, timezone

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SIZES = [1_000, 10_000, 100_000, 1_000_000]
SOURCE = ROOT / "data/synthetic/integrated_transactions.csv"
OUTPUT = ROOT / "reports/benchmarks"


def worker(size):
    import polars as pl

    from costleak.ingestion.loader import DataLoader
    from costleak.core.engine import CostLeakEngine
    from costleak.analytics.reconciliation import FinancialReconciler
    from costleak.analytics.financial import FinancialAnalytics
    from costleak.analytics.evidence import EvidenceRegistry
    from costleak.analytics.recovery import InvestigationRegistry

    stages = {}

    start = time.perf_counter()

    base = DataLoader().load(SOURCE)

    blocks = []
    remaining = size
    index = 0

    while remaining > 0:
        length = min(remaining, base.height)

        block = base.head(length).with_columns([
            (
                pl.lit(f"B{index}-") + pl.col(column)
            ).alias(column)
            for column in [
                "transaction_id",
                "invoice_id",
                "supplier_id",
                "product_id",
            ]
        ])

        blocks.append(block)
        remaining -= length
        index += 1

    df = pl.concat(blocks, rechunk=True)

    del blocks, base

    assert df.height == size
    assert df["transaction_id"].n_unique() == size

    stages["dataset_generation"] = time.perf_counter() - start

    started = time.perf_counter()

    def measure(name, function):
        print(f"Starting {name}", flush=True)
        before = time.perf_counter()
        result = function()
        stages[name] = time.perf_counter() - before
        rss = psutil.Process().memory_info().rss / 1024**2
        print(f"Finished {name}: {stages[name]:.3f}s | RSS {rss:.2f} MiB", flush=True)
        return result

    dataset_id = f"benchmark-{size}"

    analysis = measure(
        "detection",
        lambda: CostLeakEngine().analyze(df, dataset_id)
    )

    reconciliation = measure(
        "reconciliation",
        lambda: FinancialReconciler().reconcile(analysis)
    )

    financial = measure(
        "financial_analytics",
        lambda: FinancialAnalytics().analyze(
            df, reconciliation, dataset_id=dataset_id
        )
    )

    evidence = measure(
        "evidence_generation",
        lambda: EvidenceRegistry().build(
            df, analysis, reconciliation
        )
    )

    cases = measure(
        "investigation_generation",
        lambda: InvestigationRegistry().build(
            reconciliation, evidence
        )
    )

    verified = measure(
        "evidence_verification",
        evidence.verify
    )

    if not verified:
        raise RuntimeError("Evidence verification failed")

    elapsed = time.perf_counter() - started

    result = {
        "transactions": size,
        "status": "passed",
        "analysis_seconds": round(elapsed, 4),
        "transactions_per_second": round(size / elapsed, 2),
        "findings": len(analysis.findings),
        "findings_by_rule": analysis.findings_by_rule,
        "investigation_cases": len(cases),
        "evidence_records": len(evidence.records),
        "evidence_verified": verified,
        "historical_exposure": {
            item.currency: str(item.reconciled_exposure)
            for item in financial.kpis
        },
        "detector_seconds": analysis.detector_timings,
        "stage_seconds": stages,
    }

    print(json.dumps(result), flush=True)


def benchmark(size):
    print(f"\nBenchmarking {size:,} transactions...", flush=True)

    OUTPUT.mkdir(parents=True, exist_ok=True)

    log_path = OUTPUT / f"benchmark_{size}.log"

    peak = 0
    started = time.perf_counter()
    status = None

    with log_path.open("w") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--worker",
                str(size),
            ],
            cwd=ROOT,
            stdout=log,
            stderr=subprocess.STDOUT,
        )

        monitored = psutil.Process(process.pid)

        while process.poll() is None:
            try:
                rss = monitored.memory_info().rss

                peak = max(peak, rss)

                if rss > 3 * 1024**3:
                    status = "memory_limit_exceeded"
                    process.kill()
                    break

                if psutil.virtual_memory().available < 512 * 1024**2:
                    status = "low_system_memory"
                    process.kill()
                    break

            except psutil.NoSuchProcess:
                break

            if time.perf_counter() - started > 900:
                status = "timeout"
                process.kill()
                break

            time.sleep(0.05)

        process.wait()

    if status or process.returncode != 0:
        result = {
            "transactions": size,
            "status": status or "failed",
            "return_code": process.returncode,
            "log": str(log_path),
        }
    else:
        try:
            result = json.loads(
                log_path.read_text().strip().splitlines()[-1]
            )
        except (ValueError, IndexError):
            result = {
                "transactions": size,
                "status": "invalid_worker_output",
            }

    result["peak_sampled_rss_mb"] = round(peak / 1024**2, 2)
    result["wall_seconds"] = round(
        time.perf_counter() - started, 4
    )

    print(json.dumps(result, indent=2), flush=True)

    return result


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "platform": platform.platform(),
            "architecture": platform.machine(),
            "python": platform.python_version(),
            "logical_cpu_count": psutil.cpu_count(),
            "ram_gb": round(
                psutil.virtual_memory().total / 1024**3, 2
            ),
        },
        "methodology": {
            "dataset": "Replicated synthetic financial transactions",
            "memory_metric": "Sampled worker process RSS",
            "memory_limit_gib": 3,
            "timeout_seconds": 900,
            "accuracy_claim": False,
        },
        "results": [],
    }

    for size in SIZES:
        result = benchmark(size)
        report["results"].append(result)

        (OUTPUT / "scalability_results.json").write_text(
            json.dumps(report, indent=2)
        )

        if result["status"] != "passed":
            print("Stopping escalation after unsuccessful workload.")
            break

    print("\n" + "=" * 80)
    print("COSTLEAK SCALABILITY SUMMARY")
    print("=" * 80)

    for result in report["results"]:
        print(
            f"{result['transactions']:>10,} rows | "
            f"{result['status']:>15} | "
            f"{result.get('analysis_seconds', 'N/A')} seconds | "
            f"{result['peak_sampled_rss_mb']} MB RSS"
        )

    print("\nReport:", OUTPUT / "scalability_results.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int)
    args = parser.parse_args()

    if args.worker:
        worker(args.worker)
    else:
        main()
