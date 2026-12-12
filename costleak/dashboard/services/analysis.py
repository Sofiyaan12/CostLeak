from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from costleak.ingestion.loader import DataLoader
from costleak.core.engine import CostLeakEngine
from costleak.analytics.reconciliation import FinancialReconciler
from costleak.analytics.financial import FinancialAnalytics
from costleak.analytics.evidence import EvidenceRegistry
from costleak.analytics.recovery import InvestigationRegistry


@dataclass
class DashboardAnalysis:

    transactions: object
    analysis: object
    reconciliation: object
    financial: object
    evidence: object
    cases: tuple
    execution_time: float


class DashboardAnalysisService:

    def analyze_file(
        self,
        path: Path,
        dataset_id: str,
        *, date_order="auto",
    ) -> DashboardAnalysis:

        started = perf_counter()

        df = DataLoader().load(path, date_order=date_order)

        return self.analyze_frame(df, dataset_id, started)

    def analyze_frame(self, df, dataset_id, started=None):
        if started is None:
            started = perf_counter()
        analysis = CostLeakEngine().analyze(
            df,
            dataset_id=dataset_id,
        )

        reconciliation = (
            FinancialReconciler().reconcile(analysis)
        )

        financial = FinancialAnalytics().analyze(
            df,
            reconciliation,
            dataset_id=dataset_id,
        )

        evidence = EvidenceRegistry().build(
            df,
            analysis,
            reconciliation,
        )

        cases = InvestigationRegistry().build(
            reconciliation,
            evidence,
        )

        if not evidence.verify():

            raise ValueError(
                "Evidence integrity verification failed."
            )

        return DashboardAnalysis(
            transactions=df,
            analysis=analysis,
            reconciliation=reconciliation,
            financial=financial,
            evidence=evidence,
            cases=cases,
            execution_time=perf_counter() - started,
        )
