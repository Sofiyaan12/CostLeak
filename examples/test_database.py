from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
from time import perf_counter

from costleak.ingestion.loader import DataLoader
from costleak.core.engine import CostLeakEngine

from costleak.analytics.reconciliation import (
    FinancialReconciler,
)

from costleak.analytics.evidence import (
    EvidenceRegistry,
)

from costleak.analytics.recovery import (
    InvestigationRegistry,
)

from costleak.storage.database import (
    InvestigationDatabase,
    from_minor_units,
)


ROOT = Path(__file__).resolve().parents[1]


def main():

    df = DataLoader().load(
        ROOT / "data/synthetic/integrated_transactions.csv"
    )

    analysis = CostLeakEngine().analyze(
        df,
        dataset_id="costleak-integrated-2025",
    )

    reconciliation = (
        FinancialReconciler().reconcile(analysis)
    )

    evidence = EvidenceRegistry().build(
        df, analysis, reconciliation
    )

    cases = InvestigationRegistry().build(
        reconciliation, evidence
    )

    with TemporaryDirectory() as directory:

        path = (
            Path(directory) / "investigations.sqlite3"
        )

        db = InvestigationDatabase(path)

        start = perf_counter()

        first = db.import_cases(cases)

        elapsed = perf_counter() - start

        second = db.import_cases(cases)

        assert first == {
            "inserted": 290,
            "existing": 0,
        }

        assert second == {
            "inserted": 0,
            "existing": 290,
        }

        # Reopen the database to verify persistence.

        reopened = InvestigationDatabase(path)

        counts = reopened.counts()

        assert counts == {
            "datasets": 1,
            "investigation_cases": 290,
            "case_findings": 310,
            "case_evidence": 310,
        }

        assert reopened.verify_integrity()

        sample = reopened.get_case(
            cases[0].case_id
        )

        assert sample is not None

        assert sample["status"] == "pending"

        assert sample["estimated_amount"] == (
            cases[0].estimated_exposure
        )

        with reopened.connection() as conn:

            rows = conn.execute(
                """
                SELECT
                    case_type,
                    currency,
                    COUNT(*) AS cases,
                    SUM(estimated_minor) AS exposure,
                    SUM(confirmed_minor) AS confirmed,
                    SUM(recovered_minor) AS recovered
                FROM investigation_cases
                GROUP BY case_type, currency
                """
            ).fetchall()

            print("=" * 70)
            print("COSTLEAK - SQLITE INVESTIGATION DATABASE")
            print("=" * 70)

            print(f"First import : {first}")
            print(f"Second import: {second}")

            print(f"Import time  : {elapsed:.6f}s")

            print("\nDATABASE TABLES")

            for table, count in counts.items():

                print(f"{table}: {count}")

            print("\nFINANCIAL SUMMARY")

            for row in rows:

                exposure = from_minor_units(
                    row["exposure"]
                )

                confirmed = from_minor_units(
                    row["confirmed"]
                )

                recovered = from_minor_units(
                    row["recovered"]
                )

                print(
                    f"\n{row['case_type'].upper()}"
                )

                print(f"Cases     : {row['cases']}")

                print(
                    f"Exposure  : "
                    f"{row['currency']} {exposure:,.2f}"
                )

                print(
                    f"Confirmed : {confirmed:,.2f}"
                )

                print(
                    f"Recovered : {recovered:,.2f}"
                )

                assert confirmed == Decimal("0.00")

                assert recovered == Decimal("0.00")

                if row["case_type"] == "historical":

                    assert exposure == Decimal(
                        "70449948.31"
                    )

                else:

                    assert exposure == Decimal(
                        "1001388.00"
                    )

        print("\nDATABASE VERIFICATION")

        print("Persistent storage       : PASSED")
        print("Duplicate import safety  : PASSED")
        print("Foreign key integrity    : PASSED")
        print("SQLite integrity check   : PASSED")
        print("Financial precision      : PASSED")
        print("Finding coverage         : PASSED")

        print(
            f"\nDatabase size: "
            f"{path.stat().st_size / 1024:.2f} KB"
        )

        print("Temporary database cleaned on exit.")

        print("=" * 70)


if __name__ == "__main__":

    main()
