import { useState } from 'react'
import { Link } from 'react-router-dom'
import Decimal from '../utils/moneyDecimal'

import {
  Search,
  Database,
  TriangleAlert,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Copy,
  Receipt,
  TrendingUp,
  CalendarClock,
} from 'lucide-react'

import { useActiveAnalysis } from '../hooks/useActiveAnalysis'
import { useAllFindings } from '../hooks/useAnalysis'
import { CurrencySelector } from '../components/ui/CurrencySelector'
import { FilterSelect } from '../components/ui/FilterSelect'

import {
  detectionRules,
  ruleIds,
} from '../config/rules'

import {
  displayMoney,
  displayCount,
} from '../utils/display'

import type { RuleId } from '../types/api'

const PAGE_SIZE = 20

const ruleIcons = {
  'CL-001': Copy,
  'CL-002': Receipt,
  'CL-003': TrendingUp,
  'CL-004': CalendarClock,
}

const fieldClass = `
  rounded-lg border border-[var(--border)]
  bg-[var(--background)] px-3 py-2
  text-sm text-[var(--text-primary)]
`

export default function CostIntelligencePage() {
  const {
    analysis,
    analysisId,
    currency,
  } = useActiveAnalysis()

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Cost Intelligence
          </h1>

          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Identify financial leakage and prioritize
            evidence-backed investigations.
          </p>
        </div>

        <CurrencySelector />
      </section>

      {!analysis ? (
        <section className="surface flex flex-col items-center px-6 py-16 text-center">
          <Database
            size={40}
            className="mb-4 text-[var(--primary)]"
          />

          <h2 className="text-xl font-semibold">
            No active analysis
          </h2>

          <p className="mt-3 text-sm text-[var(--text-secondary)]">
            Load a dataset to explore financial findings.
          </p>

          <Link
            to="/datasets"
            className="mt-6 rounded-lg bg-[var(--primary-soft)] px-5 py-3 text-sm text-[var(--primary)]"
          >
            Open datasets
          </Link>
        </section>
      ) : (
        <>
          {analysis.is_demo && (
            <div className="surface flex items-center gap-3 p-4 text-sm text-[var(--warning)]">
              <TriangleAlert size={19} className="shrink-0" />
              Synthetic demonstration. Findings require
              human verification.
            </div>
          )}

          <FindingsWorkspace
            key={`${analysisId}:${currency}`}
            analysisId={analysisId}
            currency={currency}
          />
        </>
      )}
    </div>
  )
}

function FindingsWorkspace({
  analysisId,
  currency,
}: {
  analysisId: string
  currency: string
}) {
  const query = useAllFindings(analysisId)

  const [search, setSearch] = useState('')
  const [rule, setRule] = useState<RuleId | 'all'>('all')
  const [sort, setSort] = useState('highest')
  const [page, setPage] = useState(0)
  const [expanded, setExpanded] = useState<string | null>(null)

  if (query.isPending) {
    return (
      <section className="surface p-8 text-center" role="status">
        Loading financial findings...
      </section>
    )
  }

  if (query.isError) {
    return (
      <section className="surface space-y-4 p-6" role="alert">
        <p className="text-[var(--danger)]">
          {query.error.message}
        </p>

        <button
          onClick={() => void query.refetch()}
          className={fieldClass}
        >
          Retry
        </button>

        <Link
          to="/datasets"
          className="ml-4 text-sm text-[var(--primary)]"
        >
          Manage dataset
        </Link>
      </section>
    )
  }

  const findings = query.data.filter(
    item => item.currency === currency,
  )

  const summaries = ruleIds.map(id => {
    const records = findings.filter(
      item => item.rule_id === id,
    )

    const exposure = records.reduce(
      (total, item) =>
        total.plus(item.estimated_exposure),
      new Decimal(0),
    )

    return {
      id,
      count: records.length,
      exposure: exposure.toFixed(2),
    }
  })

  const searchTerm = search.trim().toLowerCase()

  const filtered = findings
    .filter(item => rule === 'all' || item.rule_id === rule)
    .filter(item => {
      if (!searchTerm) return true

      return [
        item.finding_id,
        item.description,
        item.rule_id,
        detectionRules[item.rule_id].name,
        ...item.transaction_ids,
        ...item.entity_ids,
      ].some(value =>
        value.toLowerCase().includes(searchTerm),
      )
    })
    .sort((a, b) => {
      const comparison = new Decimal(
        a.estimated_exposure,
      ).comparedTo(b.estimated_exposure)

      return sort === 'lowest'
        ? comparison
        : -comparison
    })

  const pageCount = Math.max(
    1,
    Math.ceil(filtered.length / PAGE_SIZE),
  )

  const currentPage = Math.min(page, pageCount - 1)

  const visible = filtered.slice(
    currentPage * PAGE_SIZE,
    (currentPage + 1) * PAGE_SIZE,
  )

  return (
    <>
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {summaries.map(summary => {
          const Icon = ruleIcons[summary.id]
          const config = detectionRules[summary.id]
          const selected = rule === summary.id

          return (
            <button
              key={summary.id}
              type="button"
              aria-pressed={selected}
              onClick={() => {
                setRule(selected ? 'all' : summary.id)
                setPage(0)
                setExpanded(null)
              }}
              className={`surface p-5 text-left transition-colors hover:bg-[var(--surface-hover)] ${
                selected
                  ? 'ring-2 ring-[var(--primary)]'
                  : ''
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <span className="text-sm text-[var(--text-secondary)]">
                  {config.name}
                </span>

                <Icon
                  size={19}
                  className="shrink-0 text-[var(--primary)]"
                />
              </div>

              <p className="mt-4 text-3xl font-semibold financial-value">
                {displayCount(summary.count)}
              </p>

              <p className="mt-3 break-all font-semibold financial-value text-[var(--warning)]">
                {displayMoney(summary.exposure, currency)}
              </p>

              <p className="mt-2 text-xs text-[var(--text-muted)]">
                {summary.id === 'CL-004'
                  ? 'Raw annualized candidate exposure'
                  : 'Raw historical exposure'}
              </p>
            </button>
          )
        })}
      </section>

      <section className="surface p-5">
        <h2 className="text-lg font-semibold">
          Findings distribution
        </h2>

        <p className="mt-2 text-xs text-[var(--text-muted)]">
          Detection counts for {currency}. Select a rule
          to filter the findings table.
        </p>

        <div className="mt-6 space-y-5">
          {summaries.map(summary => (
            <button
              key={summary.id}
              type="button"
              className="block w-full text-left"
              aria-pressed={rule === summary.id}
              onClick={() => {
                setRule(summary.id)
                setPage(0)
                setExpanded(null)
              }}
            >
              <div className="mb-2 flex justify-between gap-3 text-sm">
                <span>
                  {detectionRules[summary.id].name}
                </span>

                <span className="financial-value">
                  {summary.count}
                </span>
              </div>

              <div className="h-2 overflow-hidden rounded-full bg-[var(--border)]">
                <div
                  className="h-full rounded-full bg-[var(--primary)]"
                  style={{
                    width: `${
                      findings.length
                        ? summary.count / findings.length * 100
                        : 0
                    }%`,
                  }}
                />
              </div>
            </button>
          ))}
        </div>
      </section>

      <div className="surface flex items-start gap-3 p-4 text-sm text-[var(--text-secondary)]">
        <TriangleAlert
          size={19}
          className="shrink-0 text-[var(--warning)]"
        />

        <p>
          Historical findings may overlap. Raw rule totals
          must not be added together as recoverable savings.
          Prospective recurring expenses are separate from
          historical exposure.
        </p>
      </div>

      <section className="surface overflow-hidden">
        <div className="space-y-4 p-5">
          <div>
            <h2 className="text-lg font-semibold">
              Financial findings
            </h2>

            <p className="mt-2 text-sm text-[var(--text-secondary)]">
              {displayCount(filtered.length)} matching findings
              {' · '}{currency}
            </p>
          </div>

          <div className="cl-findings-toolbar">
            <div className="cl-search-field">
              <Search
                size={17}
                className="cl-search-icon"
              />

              <input
                aria-label="Search financial findings"
                placeholder="Search invoices, transactions..."
                value={search}
                onChange={event => {
                  setSearch(event.target.value)
                  setPage(0)
                  setExpanded(null)
                }}
                className="cl-control cl-search-input"
              />
            </div>

            <FilterSelect
              label="Detection rule"
              value={rule}
              options={[
                { value: 'all', label: 'All detection rules' },
                ...ruleIds.map(id => ({
                  value: id,
                  label: detectionRules[id].name,
                })),
              ]}
              onChange={value => {
                setRule(value as RuleId | 'all')
                setPage(0)
                setExpanded(null)
              }}
            />

            <FilterSelect
              label="Sort estimated exposure"
              value={sort}
              options={[
                { value: 'highest', label: 'Highest exposure' },
                { value: 'lowest', label: 'Lowest exposure' },
              ]}
              onChange={value => {
                setSort(value)
                setPage(0)
                setExpanded(null)
              }}
            />

            <button
              className="cl-control cl-reset-button"
              onClick={() => {
                setSearch('')
                setRule('all')
                setSort('highest')
                setPage(0)
                setExpanded(null)
              }}
            >
              Reset
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[850px] text-left text-sm">
            <thead className="border-y border-[var(--border)] bg-[var(--background)] text-xs text-[var(--text-secondary)]">
              <tr>
                <th className="px-5 py-4">Detection rule</th>
                <th className="px-5 py-4">Finding</th>
                <th className="px-5 py-4">Scope</th>
                <th className="px-5 py-4 text-right">
                  Estimated exposure
                </th>
                <th className="px-5 py-4">Status</th>
                <th className="px-5 py-4">Details</th>
              </tr>
            </thead>

            {visible.map(item => (
              <tbody
                key={item.finding_id}
                className="border-b border-[var(--border)]"
              >
                <tr className="hover:bg-[var(--surface-hover)]">
                  <td className="px-5 py-4">
                    <p className="font-medium">
                      {detectionRules[item.rule_id].name}
                    </p>

                    <p className="mt-1 text-xs text-[var(--text-muted)]">
                      {item.rule_id}
                    </p>
                  </td>

                  <td className="max-w-sm px-5 py-4">
                    {item.description}
                  </td>

                  <td className="px-5 py-4 text-[var(--text-secondary)]">
                    {detectionRules[item.rule_id].scope}
                  </td>

                  <td className="whitespace-nowrap px-5 py-4 text-right font-medium financial-value text-[var(--warning)]">
                    {displayMoney(
                      item.estimated_exposure,
                      item.currency,
                    )}
                  </td>

                  <td className="px-5 py-4">
                    <span className="rounded-md bg-[var(--background)] px-2 py-1 text-xs capitalize text-[var(--text-secondary)]">
                      {item.review_status.replaceAll('_', ' ')}
                    </span>
                  </td>

                  <td className="px-5 py-4">
                    <button
                      aria-label="Toggle finding details"
                      aria-expanded={expanded === item.finding_id}
                      onClick={() =>
                        setExpanded(
                          expanded === item.finding_id
                            ? null
                            : item.finding_id,
                        )
                      }
                      className="cl-details-button"
                    >
                      {expanded === item.finding_id
                        ? <ChevronUp size={17} />
                        : <ChevronDown size={17} />}
                    </button>
                  </td>
                </tr>

                {expanded === item.finding_id && (
                  <tr>
                    <td
                      colSpan={6}
                      className="bg-[var(--background)] p-5"
                    >
                      <div className="space-y-4">
                        <div>
                          <p className="text-xs text-[var(--text-muted)]">
                            Finding identifier
                          </p>

                          <p className="mt-1 break-all font-mono text-xs">
                            {item.finding_id}
                          </p>
                        </div>

                        <div>
                          <p className="text-xs text-[var(--text-muted)]">
                            Transaction references
                          </p>

                          <div className="mt-2 flex flex-wrap gap-2">
                            {item.transaction_ids.map(id => (
                              <span
                                key={id}
                                className="rounded border border-[var(--border)] px-2 py-1 font-mono text-xs"
                              >
                                {id}
                              </span>
                            ))}
                          </div>
                        </div>

                        <p className="text-xs text-[var(--text-secondary)]">
                          {detectionRules[item.rule_id].description}
                          {' Human verification required.'}
                        </p>
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>
            ))}
          </table>

          {visible.length === 0 && (
            <p className="p-10 text-center text-sm text-[var(--text-secondary)]">
              No findings match the current filters.
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 p-5 text-sm">
          <span className="text-[var(--text-secondary)]">
            Showing {filtered.length
              ? currentPage * PAGE_SIZE + 1
              : 0}
            {'–'}
            {Math.min(
              (currentPage + 1) * PAGE_SIZE,
              filtered.length,
            )}
            {' of '}{filtered.length}
          </span>

          <div className="flex items-center gap-3">
            <button
              aria-label="Previous page"
              disabled={currentPage === 0}
              onClick={() => {
                setPage(currentPage - 1)
                setExpanded(null)
              }}
              className={fieldClass}
            >
              <ChevronLeft size={18} />
            </button>

            <span>
              {currentPage + 1} / {pageCount}
            </span>

            <button
              aria-label="Next page"
              disabled={currentPage >= pageCount - 1}
              onClick={() => {
                setPage(currentPage + 1)
                setExpanded(null)
              }}
              className={fieldClass}
            >
              <ChevronRight size={18} />
            </button>
          </div>
        </div>
      </section>

      <footer className="text-xs text-[var(--text-muted)]">
        CostLeak · Financial findings are investigative
        signals, not confirmed financial losses.
      </footer>
    </>
  )
}
