import { ReconciliationChart } from '../components/charts/ReconciliationChart'
import { TransactionImpactChart } from '../components/charts/TransactionImpactChart'
import { FinancialCharts } from '../components/charts/FinancialCharts'
import {
  LayoutDashboard,
  Database,
  ArrowRight,
  Wallet,
  TriangleAlert,
  Percent,
  CalendarClock,
  Search,
  FolderOpen,
  ShieldCheck,
  Activity,
} from 'lucide-react'

import { Link } from 'react-router-dom'

import { useActiveAnalysis } from '../hooks/useActiveAnalysis'
import { KPICard } from '../components/ui/KPICard'
import { CurrencySelector } from '../components/ui/CurrencySelector'

import {
  displayMoney,
  displayPercent,
  displayCount,
} from '../utils/display'

export default function OverviewPage() {
  const {
    analysis,
    currency,
    selectedKPI: kpi,
  } = useActiveAnalysis()

  return (
    <div className="space-y-6">

      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Executive overview
          </h1>

          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Review spending, check estimated exposure and follow up on cases.
          </p>
        </div>

        <CurrencySelector />
      </section>

      {analysis && (
        <section className="surface flex flex-wrap items-center justify-between gap-4 p-4">
          <div className="flex min-w-0 items-center gap-3">
            <Database
              size={22}
              className="shrink-0 text-[var(--primary)]"
            />

            <div className="min-w-0">
              <p className="break-all text-sm font-medium">
                {analysis.dataset_name}
              </p>

              <p className="mt-1 text-xs text-[var(--text-muted)]">
                {displayCount(analysis.transactions)}
                {' transactions · '}
                {analysis.is_demo
                  ? 'Synthetic demonstration'
                  : 'Uploaded dataset'}
              </p>
            </div>
          </div>

          <Link
            to="/datasets"
            className="
              rounded-lg border border-[var(--border)]
              px-4 py-2 text-sm text-[var(--primary)]
            "
          >
            Manage dataset
          </Link>
        </section>
      )}

      {analysis?.is_demo && (
        <div
          role="note"
          className="
            flex items-start gap-3 rounded-lg
            border border-[var(--border)]
            bg-[var(--surface)] p-4
            text-sm text-[var(--warning)]
          "
        >
          <TriangleAlert size={19} className="shrink-0" />

          Synthetic demonstration. Estimated exposure
          does not represent confirmed losses or
          recovered company funds.
        </div>
      )}

      {analysis && <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">

        <KPICard
          label="Total paid expenditure"
          value={displayMoney(kpi?.total_paid_spend, currency)}
          description={
            kpi
              ? `${displayCount(kpi.paid_transactions)} paid transactions`
              : 'Awaiting analysis'
          }
          icon={Wallet}
        />

        <KPICard
          label="Historical estimated exposure"
          value={displayMoney(kpi?.reconciled_exposure, currency)}
          description="After overlapping findings are reconciled"
          icon={TriangleAlert}
          tone="warning"
        />

        <KPICard
          label="Financial exposure rate"
          value={displayPercent(kpi?.exposure_rate_pct)}
          description="Estimated historical exposure / paid spend"
          icon={Percent}
          tone="warning"
        />

        <KPICard
          label="Annualized review exposure"
          value={displayMoney(kpi?.annualized_review_exposure, currency)}
          description="Prospective opportunity requiring review"
          icon={CalendarClock}
        />

        <KPICard
          label="Financial findings"
          value={displayCount(analysis?.findings)}
          description="Detected findings across all currencies"
          icon={Search}
        />

        <KPICard
          label="Investigation cases"
          value={displayCount(analysis?.investigation_cases)}
          description="Investigation cases across all currencies"
          icon={FolderOpen}
        />

      </section>}

      {!analysis && (
        <section className="surface welcome">
          <LayoutDashboard
            size={40}
            className="mb-5 text-[var(--primary)]"
          />

          <h2 className="text-xl font-semibold">
            No active analysis
          </h2>

          <p className="mt-3 max-w-md text-sm text-[var(--text-secondary)]">
            Upload a file or run the demo to see spending by supplier, compare prices and review unusual payments.
          </p>

          <Link
            to="/datasets"
            className="
              mt-6 flex items-center gap-2 rounded-lg
              bg-[var(--primary-soft)] px-5 py-3
              text-sm font-medium text-[var(--primary)]
            "
          >
            <Database size={17} />
            Open datasets
            <ArrowRight size={17} />
          </Link>
          <div className="mt-7 flex flex-wrap gap-5 text-sm font-medium">
            <Link to="/warehouse">Browse saved datasets →</Link>
            <Link to="/help">How it works →</Link>
          </div>
        </section>
      )}

      {analysis && !kpi && (
        <section className="surface p-5">
          No currency-level financial metrics are
          available for this dataset.
        </section>
      )}

      {analysis && kpi && (
        <section className="grid gap-5 lg:grid-cols-2">

          <article className="surface p-6">
            <h2 className="text-lg font-semibold">
              Financial reconciliation
            </h2>

            <p className="mt-2 text-xs text-[var(--text-muted)]">
              Preventing double counting of historical exposure.
            </p>

            <ReconciliationChart kpi={kpi} />

            <div className="mt-5 space-y-4">
              <div className="flex flex-wrap justify-between gap-2 text-sm">
                <span className="text-[var(--text-secondary)]">
                  Raw estimated exposure
                </span>

                <span className="financial-value">
                  {displayMoney(kpi.raw_exposure, currency)}
                </span>
              </div>

              <div className="flex flex-wrap justify-between gap-2 text-sm">
                <span className="text-[var(--text-secondary)]">
                  Less: overlap adjustment
                </span>

                <span className="financial-value text-[var(--success)]">
                  {displayMoney(kpi.overlap_adjustment, currency)}
                </span>
              </div>

              <div className="border-t border-[var(--border)] pt-4">
                <div className="flex flex-wrap justify-between gap-2">
                  <span className="font-medium">
                    Reconciled exposure
                  </span>

                  <span className="financial-value font-semibold text-[var(--warning)]">
                    {displayMoney(kpi.reconciled_exposure, currency)}
                  </span>
                </div>
              </div>
            </div>
          </article>

          <article className="surface p-6">
            <h2 className="text-lg font-semibold">
              Transaction impact
            </h2>

            <TransactionImpactChart kpi={kpi} />

            <div className="mt-5 space-y-4">
              {[
                ['Paid transactions', displayCount(kpi.paid_transactions)],
                ['Affected transactions', displayCount(kpi.affected_transactions)],
                ['Affected transaction rate', displayPercent(kpi.affected_transaction_rate_pct)],
              ].map(([label, value]) => (
                <div
                  key={label}
                  className="flex justify-between gap-3 text-sm"
                >
                  <span className="text-[var(--text-secondary)]">
                    {label}
                  </span>

                  <span className="financial-value font-medium">
                    {value}
                  </span>
                </div>
              ))}
            </div>
          </article>

        </section>
      )}

      {analysis && (
        <section className="grid gap-4 sm:grid-cols-2">
          <KPICard
            label="Evidence integrity"
            value={analysis.evidence_verified
              ? 'Verified'
              : 'Verification failed'}
            description={`${displayCount(analysis.evidence_records)} evidence records`}
            icon={ShieldCheck}
            tone={analysis.evidence_verified
              ? 'success'
              : 'warning'}
          />

          <KPICard
            label="Analysis execution time"
            value={`${analysis.execution_time.toFixed(3)} s`}
            description="Backend-reported processing time"
            icon={Activity}
          />
        </section>
      )}

      {analysis && <FinancialCharts />}

      <footer className="text-xs text-[var(--text-muted)]">
        CostLeak · Estimated exposure requires human
        verification before financial recovery decisions.
      </footer>

    </div>
  )
}
