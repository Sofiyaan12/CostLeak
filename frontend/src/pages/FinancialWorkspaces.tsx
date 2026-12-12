import { api } from '../services/api'
import { useState } from 'react'
import Decimal from 'decimal.js'
import {
  Building2,
  Wallet,
  TriangleAlert,
  Percent,
  CalendarClock,
  Search,
  ShieldCheck,
  FileText,
  Download,
  CheckCircle,
} from 'lucide-react'

import { useActiveAnalysis } from '../hooks/useActiveAnalysis'
import { useTheme } from '../hooks/useTheme'
import {
  useAllSuppliers,
  useAllFindings,
} from '../hooks/useAnalysis'
import {
  useWorkspaceCases,
  useWorkspaceEvidence,
  recordText,
} from '../hooks/useWorkspaceData'

import { KPICard } from '../components/ui/KPICard'
import { ExposureChart } from '../components/charts/ExposureChart'
import {
  Workspace,
  Panel,
  Notice,
  QueryState,
  DataTable,
  RecordDetails,
} from '../components/ui/Workspace'

import {
  displayMoney,
  displayCount,
  displayPercent,
} from '../utils/display'

import type { FinancialRecord } from '../types/api'

const money = displayMoney
const count = displayCount
const percent = displayPercent

function sum(values: string[]) {
  return values.reduce(
    (total, value) => total.plus(value),
    new Decimal(0),
  ).toFixed(2)
}

function Status({ value }: { value: string }) {
  return (
    <span className="cl-status">
      {value ? value.replaceAll('_', ' ') : 'Unavailable'}
    </span>
  )
}

/* SUPPLIERS */

export function SuppliersPage() {
  const { analysisId, currency } = useActiveAnalysis()
  const { theme } = useTheme()
  const query = useAllSuppliers(analysisId)
  const [sort, setSort] = useState('exposure')

  const items = (query.data ?? []).filter(
    item => item.currency === currency
  )

  const sorted = [...items].sort((a, b) => {
    if (sort === 'name') {
      return a.entity_name.localeCompare(b.entity_name)
    }

    if (sort === 'spend') {
      return new Decimal(b.paid_spend).cmp(a.paid_spend)
    }

    return new Decimal(b.reconciled_exposure).cmp(a.reconciled_exposure)
  })

  const spend = sum(items.map(item => item.paid_spend))
  const exposure = sum(items.map(item => item.reconciled_exposure))
  const affected = items.filter(
    item => item.affected_transactions > 0
  ).length

  const rate = new Decimal(spend).gt(0)
    ? new Decimal(exposure).div(spend).mul(100).toFixed(2)
    : null

  return (
    <Workspace
      title="Supplier Intelligence"
      description="Analyze supplier expenditure and reconciled historical exposure."
    >
      <QueryState
        pending={query.isPending}
        error={query.isError}
        retry={() => void query.refetch()}
      >
        <div className="cl-kpi-grid">
          <KPICard label="Total suppliers" value={count(items.length)} description="Suppliers in selected currency" icon={Building2} />
          <KPICard label="Affected suppliers" value={count(affected)} description="Suppliers associated with findings" icon={TriangleAlert} tone="warning" />
          <KPICard label="Paid expenditure" value={money(spend, currency)} description="Total paid supplier spend" icon={Wallet} />
          <KPICard label="Historical exposure" value={money(exposure, currency)} description="Reconciled potential exposure" icon={TriangleAlert} tone="warning" />
          <KPICard label="Exposure rate" value={percent(rate)} description="Exposure relative to paid spend" icon={Percent} />
        </div>

        <ExposureChart
          title="Top suppliers by historical exposure"
          items={items}
          currency={currency}
          dark={theme === 'dark'}
          limit={10}
        />

        <DataTable
          key={`${analysisId}:${currency}`}
          title="Supplier directory"
          items={sorted}
          rowKey={item => item.entity_id}
          searchable={item => `${item.entity_id} ${item.entity_name}`}
          filter={{
            label: 'Sort suppliers',
            value: sort,
            onChange: setSort,
            options: [
              { value: 'exposure', label: 'Highest exposure' },
              { value: 'spend', label: 'Highest spend' },
              { value: 'name', label: 'Supplier name' },
            ],
          }}
          columns={[
            { label: 'Supplier', render: item => <><p className="font-medium">{item.entity_name}</p><p className="mt-1 text-xs text-[var(--text-muted)]">{item.entity_id}</p></> },
            { label: 'Paid spend', render: item => money(item.paid_spend, currency) },
            { label: 'Transactions', render: item => count(item.paid_transactions) },
            { label: 'Affected', render: item => count(item.affected_transactions) },
            { label: 'Exposure', render: item => <span className="text-[var(--warning)]">{money(item.reconciled_exposure, currency)}</span> },
            { label: 'Exposure rate', render: item => percent(item.exposure_rate_pct) },
          ]}
          details={item => <RecordDetails record={item} />}
        />

        <Notice>
          Supplier exposure is an analytical signal, not proof of supplier misconduct.
        </Notice>
      </QueryState>
    </Workspace>
  )
}

/* RECURRING EXPENSES */

export function RecurringPage() {
  const { analysisId, currency, selectedKPI } = useActiveAnalysis()
  const query = useAllFindings(analysisId)
  const [sort, setSort] = useState('highest')

  const items = (query.data ?? [])
    .filter(item => item.rule_id === 'CL-004' && item.currency === currency)
    .sort((a, b) =>
      sort === 'highest'
        ? new Decimal(b.estimated_exposure).cmp(a.estimated_exposure)
        : new Decimal(a.estimated_exposure).cmp(b.estimated_exposure)
    )

  return (
    <Workspace
      title="Recurring Expenses"
      description="Identify potentially redundant recurring financial commitments."
    >
      <QueryState
        pending={query.isPending}
        error={query.isError}
        retry={() => void query.refetch()}
      >
        <div className="cl-kpi-grid">
          <KPICard label="Redundancy candidates" value={count(items.length)} description="Potentially overlapping commitments" icon={CalendarClock} />
          <KPICard label="Annualized review exposure" value={money(selectedKPI?.annualized_review_exposure, currency)} description="Engine-calculated prospective exposure" icon={Wallet} tone="warning" />
          <KPICard label="Subscription inventory" value="Unavailable" description="Requires recurring inventory endpoint" icon={FileText} />
        </div>

        <Notice>
          Annualized exposure represents possible future savings, not historical cash recovery. Subscription cancellation requires contract and usage verification.
        </Notice>

        <DataTable
          key={`${analysisId}:${currency}`}
          title="Recurring redundancy findings"
          items={items}
          rowKey={item => item.finding_id}
          searchable={item => `${item.description} ${item.finding_id} ${item.entity_ids.join(' ')}`}
          filter={{
            label: 'Sort recurring exposure',
            value: sort,
            onChange: setSort,
            options: [
              { value: 'highest', label: 'Highest exposure' },
              { value: 'lowest', label: 'Lowest exposure' },
            ],
          }}
          columns={[
            { label: 'Finding', render: item => item.description },
            { label: 'Annualized candidate exposure', render: item => money(item.estimated_exposure, currency) },
            { label: 'Payment references', render: item => count(item.transaction_ids.length) },
            { label: 'Status', render: item => <Status value={item.review_status} /> },
          ]}
          details={item => <RecordDetails record={item} />}
        />
      </QueryState>
    </Workspace>
  )
}

/* INVESTIGATIONS */

export function InvestigationsPage() {
  const { analysisId, currency } = useActiveAnalysis()
  const query = useWorkspaceCases(analysisId)
  const [status, setStatus] = useState('all')

  const items = (query.data ?? []).filter(
    item => recordText(item, 'currency') === currency
  )

  const filtered = items.filter(
    item => status === 'all' || recordText(item, 'status') === status
  )

  const statusCount = (value: string) =>
    items.filter(item => recordText(item, 'status') === value).length

  return (
    <Workspace
      title="Investigations"
      description="Review financial cases and supporting evidence."
    >
      <QueryState
        pending={query.isPending}
        error={query.isError}
        retry={() => void query.refetch()}
      >
        <div className="cl-kpi-grid">
          <KPICard label="Total cases" value={count(items.length)} description="Cases in selected currency" icon={Search} />
          <KPICard label="Pending review" value={count(statusCount('pending'))} description="Awaiting human assessment" icon={TriangleAlert} tone="warning" />
          <KPICard label="Under review" value={count(statusCount('under_review'))} description="Active investigations" icon={FileText} />
          <KPICard label="Confirmed cases" value={count(statusCount('confirmed'))} description="Cases with confirmed status" icon={CheckCircle} tone="success" />
        </div>

        <Notice>
          This workspace currently supports case inspection. Review and approval actions require persistent workflow API integration.
        </Notice>

        <DataTable
          key={`${analysisId}:${currency}`}
          title="Investigation cases"
          items={filtered}
          rowKey={item => recordText(item, 'case_id')}
          searchable={item => JSON.stringify(item)}
          filter={{
            label: 'Case status',
            value: status,
            onChange: setStatus,
            options: [
              { value: 'all', label: 'All statuses' },
              { value: 'pending', label: 'Pending' },
              { value: 'under_review', label: 'Under review' },
              { value: 'confirmed', label: 'Confirmed' },
              { value: 'rejected', label: 'Rejected' },
              { value: 'resolved', label: 'Resolved' },
            ],
          }}
          columns={[
            { label: 'Case ID', render: item => <span title={recordText(item, 'case_id')}>{recordText(item, 'case_id').slice(0, 22)}…</span> },
            { label: 'Case type', render: item => recordText(item, 'case_type') || '—' },
            { label: 'Estimated exposure', render: item => money(recordText(item, 'estimated_exposure'), currency) },
            { label: 'Status', render: item => <Status value={recordText(item, 'status')} /> },
          ]}
          details={item => <RecordDetails record={item} />}
        />
      </QueryState>
    </Workspace>
  )
}

/* RECOVERY */

function readTotal(items: FinancialRecord[], field: string): string | null {
  const values = items.map(item => recordText(item, field))

  if (values.some(value => !value)) return null

  try {
    if (values.some(value => {
      const amount = new Decimal(value)
      return !amount.isFinite() || amount.lt(0)
    })) return null

    return sum(values)
  } catch {
    return null
  }
}

export function RecoveryPage() {
  const { analysisId, currency, selectedKPI } = useActiveAnalysis()
  const query = useWorkspaceCases(analysisId)

  const items = (query.data ?? []).filter(item =>
    recordText(item, 'currency') === currency &&
    recordText(item, 'case_type') === 'historical'
  )

  const confirmed = readTotal(items, 'confirmed_amount')
  const recovered = readTotal(items, 'recovered_amount')

  const outstanding =
    confirmed !== null && recovered !== null &&
    new Decimal(confirmed).gte(recovered)
      ? new Decimal(confirmed).minus(recovered).toFixed(2)
      : null

  return (
    <Workspace
      title="Financial Recovery"
      description="Distinguish estimated exposure from confirmed and recorded recovery."
    >
      <QueryState
        pending={query.isPending}
        error={query.isError}
        retry={() => void query.refetch()}
      >
        <div className="cl-kpi-grid">
          <KPICard label="Estimated exposure" value={money(selectedKPI?.reconciled_exposure, currency)} description="Reconciled historical estimate" icon={TriangleAlert} tone="warning" />
          <KPICard label="Confirmed amount" value={money(confirmed, currency)} description="Amount in current case records" icon={CheckCircle} />
          <KPICard label="Recorded recovery" value={money(recovered, currency)} description="Recovery in current case records" icon={Wallet} tone="success" />
          <KPICard label="Outstanding balance" value={money(outstanding, currency)} description="Confirmed less recorded recovery" icon={Wallet} />
        </div>

        <Notice>
          These values reflect the current analysis case snapshot, not a verified bank ledger. Recording payments and maintaining persistent recovery history require additional API integration.
        </Notice>

        <DataTable
          key={`${analysisId}:${currency}`}
          title="Historical recovery cases"
          items={items}
          rowKey={item => recordText(item, 'case_id')}
          searchable={item => JSON.stringify(item)}
          columns={[
            { label: 'Case ID', render: item => <span title={recordText(item, 'case_id')}>{recordText(item, 'case_id').slice(0, 22)}…</span> },
            { label: 'Estimated', render: item => money(recordText(item, 'estimated_exposure'), currency) },
            { label: 'Confirmed', render: item => money(recordText(item, 'confirmed_amount'), currency) },
            { label: 'Recorded recovery', render: item => money(recordText(item, 'recovered_amount'), currency) },
            { label: 'Status', render: item => <Status value={recordText(item, 'status')} /> },
          ]}
          details={item => <RecordDetails record={item} />}
        />
      </QueryState>
    </Workspace>
  )
}

/* AUDIT TRAIL */

export function AuditPage() {
  const { analysisId, analysis } = useActiveAnalysis()
  const query = useWorkspaceEvidence(analysisId)
  const items = query.data ?? []

  return (
    <Workspace
      title="Audit Trail"
      description="Inspect financial evidence and analysis integrity."
    >
      <div className="cl-kpi-grid">
        <KPICard label="Evidence records" value={count(analysis?.evidence_records)} description="Across all dataset currencies" icon={FileText} />
        <KPICard label="Registry integrity" value={analysis?.evidence_verified ? 'Verified' : 'Not verified'} description="Backend analysis integrity result" icon={ShieldCheck} tone={analysis?.evidence_verified ? 'success' : 'warning'} />
        <KPICard label="Workflow audit history" value="Unavailable" description="Persistent event API required" icon={CalendarClock} />
      </div>

      <Notice>
        The evidence registry is dataset-wide. Currency selection does not filter this registry. Evidence integrity verification is not equivalent to verification of the persistent workflow audit chain.
      </Notice>

      <QueryState
        pending={query.isPending}
        error={query.isError}
        retry={() => void query.refetch()}
      >
        <DataTable
          key={analysisId}
          title="Evidence registry"
          items={items}
          rowKey={item => recordText(item, 'finding_id')}
          searchable={item => `${recordText(item, 'finding_id')} ${recordText(item, 'rule_id')} ${recordText(item, 'evidence_hash')}`}
          columns={[
            { label: 'Finding ID', render: item => <span title={recordText(item, 'finding_id')}>{recordText(item, 'finding_id').slice(0, 24)}…</span> },
            { label: 'Detection rule', render: item => recordText(item, 'rule_id') || '—' },
            { label: 'Evidence hash', render: item => <code title={recordText(item, 'evidence_hash')}>{recordText(item, 'evidence_hash').slice(0, 24)}…</code> },
          ]}
          details={item => <RecordDetails record={item} />}
        />
      </QueryState>
    </Workspace>
  )
}

/* REPORTS */

export function ReportsPage() {
  const { analysis, currency, selectedKPI } = useActiveAnalysis()
  const [pdfLoading, setPdfLoading] = useState(false)
  const [pdfError, setPdfError] = useState<string | null>(null)

  async function exportPDF() {
    if (!analysis || !selectedKPI || pdfLoading) return

    setPdfLoading(true)
    setPdfError(null)

    try {
      const blob = await api.executiveReport(
        analysis.analysis_id,
        currency,
      )

      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')

      link.href = url
      link.download = `costleak-executive-${currency}.pdf`

      document.body.appendChild(link)
      link.click()
      link.remove()

      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (error) {
      setPdfError(
        error instanceof Error
          ? error.message
          : 'Unable to generate the executive report.',
      )
    } finally {
      setPdfLoading(false)
    }
  }

  function exportReport() {
    if (!analysis || !selectedKPI) return

    const report = {
      application: 'CostLeak',
      report_type: 'financial_summary',
      exported_at: new Date().toISOString(),
      analysis_id: analysis.analysis_id,
      dataset_name: analysis.dataset_name,
      synthetic: analysis.is_demo,
      currency,
      financial_summary: selectedKPI,
      dataset_summary: {
        transactions: analysis.transactions,
        findings: analysis.findings,
        investigation_cases: analysis.investigation_cases,
        evidence_records: analysis.evidence_records,
        evidence_verified: analysis.evidence_verified,
      },
      disclaimer: 'Estimated exposure is not confirmed fraud or recovered money. Dataset counts include all currencies.',
    }

    const blob = new Blob(
      [JSON.stringify(report, null, 2)],
      { type: 'application/json' },
    )

    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')

    link.href = url
    link.download = `costleak-summary-${currency}.json`
    link.click()

    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return (
    <Workspace
      title="Reports"
      description="Generate transparent financial analysis summaries."
    >
      <div className="cl-kpi-grid">
        <KPICard label="Transactions analyzed" value={count(analysis?.transactions)} description="Entire dataset" icon={FileText} />
        <KPICard label="Financial findings" value={count(analysis?.findings)} description="Entire dataset" icon={Search} />
        <KPICard label="Evidence integrity" value={analysis?.evidence_verified ? 'Verified' : 'Not verified'} description="Current analysis result" icon={ShieldCheck} />
      </div>

      <Panel
        title="Financial summary"
        description={`Monetary results for ${currency || 'selected currency'}.`}
      >
        <div className="space-y-3">
          {[
            ['Total paid expenditure', selectedKPI?.total_paid_spend],
            ['Raw historical exposure', selectedKPI?.raw_exposure],
            ['Overlap adjustment', selectedKPI?.overlap_adjustment],
            ['Reconciled exposure', selectedKPI?.reconciled_exposure],
            ['Annualized review exposure', selectedKPI?.annualized_review_exposure],
          ].map(([label, value]) => (
            <div key={label} className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] py-3 text-sm">
              <span className="text-[var(--text-secondary)]">{label}</span>
              <span className="financial-value font-medium">{money(value, currency)}</span>
            </div>
          ))}
        </div>
      </Panel>

      <Panel title="Export center" description="Download analysis results locally.">
        <div className="grid gap-4 md:grid-cols-2">
          <article className="rounded-xl border border-[var(--border)] p-5 space-y-3">
            <FileText size={24} className="text-[var(--primary)]" />
            <h3 className="font-semibold">Financial summary JSON</h3>
            <p className="text-sm text-[var(--text-secondary)]">
              Currency-specific financial metrics and dataset metadata.
            </p>
            <button className="cl-action" disabled={!selectedKPI} onClick={exportReport}>
              <Download size={16} /> Download JSON
            </button>
          </article>

          <article className="rounded-xl border border-[var(--border)] p-5 space-y-3">
            <FileText size={24} className="text-[var(--text-secondary)]" />
            <h3 className="font-semibold">Executive PDF report</h3>
            <p className="text-sm text-[var(--text-secondary)]">
              Formatted financial report with charts and methodology.
            </p>
            <button
              className="cl-action"
              disabled={!selectedKPI || pdfLoading}
              aria-busy={pdfLoading}
              onClick={() => void exportPDF()}
            >
              <Download size={16} />
              {pdfLoading ? 'Generating PDF...' : 'Download PDF'}
            </button>

            {pdfError && (
              <p role="alert" className="text-sm text-[var(--danger)]">
                {pdfError}
              </p>
            )}
          </article>
        </div>
      </Panel>
    </Workspace>
  )
}
