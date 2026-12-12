from pathlib import Path
import json

from costleak.core.engine import CostLeakEngine


ROOT = Path(__file__).resolve().parents[1]


def main():

    engine = CostLeakEngine()

    result = engine.analyze_file(
        path=ROOT / "data/synthetic/integrated_transactions.csv",
        dataset_id="costleak-integrated-2025",
    )

    print("=" * 70)
    print("COSTLEAK - UNIFIED FINANCIAL INTELLIGENCE ENGINE")
    print("=" * 70)

    print(f"Dataset ID          : {result.dataset_id}")

    print(f"Transactions scanned: {result.total_transactions:,}")

    print(f"Total findings      : {result.total_findings:,}")

    print(f"Execution time      : {result.execution_time:.6f}s")

    if result.execution_time > 0:

        print(
            f"Throughput          : "
            f"{result.total_transactions / result.execution_time:,.0f} rows/s"
        )

    print("\nTOTAL TRANSACTION VALUE")

    for currency, amount in result.total_spend_by_currency.items():

        print(f"{currency}: {amount:,.2f}")

    print("\nDETECTION ENGINE RESULTS")

    for rule, count in result.findings_by_rule.items():

        print(
            f"{rule}: {count:,} findings | "
            f"{result.detector_timings[rule]:.6f}s"
        )

    print("\nRAW FINANCIAL EXPOSURE BY RULE")

    for rule, amounts in result.raw_exposure_by_rule.items():

        for currency, amount in amounts.items():

            print(f"{rule}: {currency} {amount:,.2f}")

    print("\nEVIDENCE VERIFICATION")

    ids = [
        finding.finding_id
        for finding in result.findings
    ]

    assert len(ids) == len(set(ids))

    assert all(
        finding.transaction_ids
        for finding in result.findings
    )

    print("Unique finding identifiers: PASSED")

    print("Transaction evidence      : PASSED")

    reports = ROOT / "reports"

    reports.mkdir(exist_ok=True)

    output = reports / "unified_findings.json"

    with output.open("w", encoding="utf-8") as file:

        json.dump(
            result.to_dict(),
            file,
            indent=2,
            ensure_ascii=False,
        )

    print(f"\nReport generated: {output}")

    print("\nWARNING:")

    print("Raw detector exposures may overlap.")

    print("Do not sum them as confirmed savings.")

    print("Financial reconciliation is pending.")

    print("=" * 70)


if __name__ == "__main__":

    main()
