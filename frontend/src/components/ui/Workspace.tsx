import { useState } from 'react'
import type { ReactNode } from 'react'
import { Database, Search, TriangleAlert, ChevronLeft, ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { CurrencySelector } from './CurrencySelector'
import { FilterSelect } from './FilterSelect'
import { useActiveAnalysis } from '../../hooks/useActiveAnalysis'

export function Workspace({
  title,
  description,
  children,
}: {
  title: string
  description: string
  children: ReactNode
}) {
  const { analysis } = useActiveAnalysis()

  return (
    <div className="space-y-6 min-w-0">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {title}
          </h1>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            {description}
          </p>
        </div>
        <CurrencySelector />
      </section>

      {!analysis ? (
        <section className="surface flex flex-col items-center px-6 py-16 text-center">
          <Database size={36} className="text-[var(--primary)]" />
          <h2 className="mt-4 text-xl font-semibold">
            No active analysis
          </h2>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Load a dataset to access this workspace.
          </p>
          <Link to="/datasets" className="cl-action mt-6">
            Open datasets
          </Link>
        </section>
      ) : (
        <>
          {analysis.is_demo && (
            <Notice>
              Synthetic demonstration. Financial findings require human verification.
            </Notice>
          )}
          {children}
        </>
      )}
    </div>
  )
}

export function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="surface flex items-start gap-3 p-4 text-sm text-[var(--text-secondary)]">
      <TriangleAlert size={19} className="shrink-0 text-[var(--warning)]" />
      <div>{children}</div>
    </div>
  )
}

export function Panel({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: ReactNode
}) {
  return (
    <section className="surface min-w-0 p-5 space-y-4">
      <div>
        <h2 className="text-lg font-semibold">{title}</h2>
        {description && (
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            {description}
          </p>
        )}
      </div>
      {children}
    </section>
  )
}

export function QueryState({
  pending,
  error,
  retry,
  children,
}: {
  pending: boolean
  error: boolean
  retry: () => void
  children: ReactNode
}) {
  if (pending) {
    return (
      <div role="status" className="surface p-10 text-center text-sm text-[var(--text-secondary)]">
        Loading financial records...
      </div>
    )
  }

  if (error) {
    return (
      <Panel title="Unable to load records">
        <p role="alert" className="text-sm text-[var(--danger)]">
          Check the backend connection or run the analysis again.
        </p>
        <button className="cl-action" onClick={retry}>Retry</button>
      </Panel>
    )
  }

  return <>{children}</>
}

interface Column<T> {
  label: string
  render: (item: T) => ReactNode
}

export function DataTable<T>({
  title,
  items,
  columns,
  rowKey,
  searchable,
  details,
  filter,
}: {
  title: string
  items: T[]
  columns: Column<T>[]
  rowKey: (item: T) => string
  searchable: (item: T) => string
  details?: (item: T) => ReactNode
  filter?: {
    label: string
    value: string
    options: { value: string; label: string }[]
    onChange: (value: string) => void
  }
}) {
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const [expanded, setExpanded] = useState<string | null>(null)

  const filtered = items.filter(item =>
    searchable(item).toLowerCase().includes(search.trim().toLowerCase())
  )

  const pageSize = 20
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize))
  const current = Math.min(page, pages - 1)
  const visible = filtered.slice(current * pageSize, (current + 1) * pageSize)

  return (
    <section className="surface overflow-hidden min-w-0">
      <div className="space-y-4 p-5">
        <div>
          <h2 className="text-lg font-semibold">{title}</h2>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            {filtered.length.toLocaleString()} matching records
          </p>
        </div>

        <div className="cl-workspace-toolbar">
          <div className="cl-search-field">
            <Search size={17} className="cl-search-icon" />
            <input
              aria-label={`Search ${title}`}
              className="cl-control cl-search-input"
              placeholder="Search records..."
              value={search}
              onChange={event => {
                setSearch(event.target.value)
                setPage(0)
                setExpanded(null)
              }}
            />
          </div>

          {filter && (
            <FilterSelect
              label={filter.label}
              value={filter.value}
              options={filter.options}
              onChange={value => {
                filter.onChange(value)
                setPage(0)
                setExpanded(null)
              }}
            />
          )}

          <button
            className="cl-control cl-reset-button"
            onClick={() => {
              setSearch('')
              setPage(0)
              setExpanded(null)
              if (filter?.options[0]) {
                filter.onChange(filter.options[0].value)
              }
            }}
          >
            Reset
          </button>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="cl-workspace-table">
          <thead>
            <tr>
              {columns.map(column => (
                <th key={column.label}>{column.label}</th>
              ))}
              {details && <th>Details</th>}
            </tr>
          </thead>

          {visible.map(item => {
            const id = rowKey(item)

            return (
              <tbody key={id}>
                <tr>
                  {columns.map(column => (
                    <td key={column.label}>{column.render(item)}</td>
                  ))}
                  {details && (
                    <td>
                      <button
                        className="cl-details-button"
                        aria-expanded={expanded === id}
                        aria-label={`Toggle details for ${id}`}
                        onClick={() => setExpanded(expanded === id ? null : id)}
                      >
                        {expanded === id ? '−' : '+'}
                      </button>
                    </td>
                  )}
                </tr>

                {details && expanded === id && (
                  <tr>
                    <td colSpan={columns.length + 1}>
                      {details(item)}
                    </td>
                  </tr>
                )}
              </tbody>
            )
          })}
        </table>

        {visible.length === 0 && (
          <p className="p-10 text-center text-sm text-[var(--text-secondary)]">
            No matching records.
          </p>
        )}
      </div>

      <div className="flex items-center justify-between gap-3 p-4">
        <span className="text-xs text-[var(--text-secondary)]">
          Page {current + 1} of {pages}
        </span>

        <div className="flex gap-2">
          <button
            className="cl-details-button"
            aria-label="Previous page"
            disabled={current === 0}
            onClick={() => {
              setPage(current - 1)
              setExpanded(null)
            }}
          >
            <ChevronLeft size={16} />
          </button>

          <button
            className="cl-details-button"
            aria-label="Next page"
            disabled={current + 1 >= pages}
            onClick={() => {
              setPage(current + 1)
              setExpanded(null)
            }}
          >
            <ChevronRight size={16} />
          </button>
        </div>
      </div>
    </section>
  )
}

function readableLabel(key: string) {
  const words = key.replace(/_/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2')
  return words.charAt(0).toUpperCase() + words.slice(1)
}
function ReadableValue({ value }: { value: unknown }) {
  if (value == null) return <span>Not available</span>
  if (typeof value === 'boolean') return <span>{value ? 'Yes' : 'No'}</span>
  if (Array.isArray(value)) return value.length ? <ol className="list-decimal pl-5 space-y-2">{value.map((v,i)=><li key={i}><ReadableValue value={v}/></li>)}</ol> : <span>None</span>
  if (typeof value === 'object') return <dl className="space-y-2">{Object.entries(value).map(([k,v])=><div key={k} className="grid gap-1 sm:grid-cols-[minmax(110px,1fr)_2fr] border-b border-[var(--border)] py-2"><dt className="font-medium">{readableLabel(k)}</dt><dd className="min-w-0 break-words"><ReadableValue value={v}/></dd></div>)}</dl>
  return <span className="break-all tabular-nums">{String(value)}</span>
}
export function RecordDetails({ record }: { record: unknown }) {
  return <section className="p-4 text-sm space-y-2"><h3 className="font-semibold">Record details</h3><ReadableValue value={record}/></section>
}
