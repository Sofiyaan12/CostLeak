import { useActiveAnalysis } from '../../hooks/useActiveAnalysis'
import { useTheme } from '../../hooks/useTheme'

import {
  useDepartments,
  useCategories,
  useAllSuppliers,
} from '../../hooks/useAnalysis'

import { ExposureChart } from './ExposureChart'

export function FinancialCharts() {
  const {
    analysisId,
    currency,
    hasAnalysis,
  } = useActiveAnalysis()

  const { theme } = useTheme()

  const departments = useDepartments(analysisId)
  const categories = useCategories(analysisId)
  const suppliers = useAllSuppliers(analysisId)

  if (!hasAnalysis || !currency) return null

  const dark = theme === 'dark'

  const charts = [
    {
      title: 'Historical exposure by department',
      items: departments.data?.items ?? [],
      query: departments,
    },
    {
      title: 'Historical exposure by category',
      items: categories.data?.items ?? [],
      query: categories,
    },
    {
      title: 'Top suppliers by historical exposure',
      items: suppliers.data ?? [],
      query: suppliers,
    },
  ]

  return (
    <section className="space-y-4">

      <div>
        <h2 className="text-xl font-semibold">
          Financial analytics
        </h2>

        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Explore expenditure exposure across
          departments, categories and suppliers.
        </p>
      </div>

      <div className="grid gap-5 xl:grid-cols-2">

        {charts.map(({ title, items, query }) => (
          <div
            key={title}
            className={
              title === 'Top suppliers by historical exposure'
                ? 'min-w-0 xl:col-span-2'
                : 'min-w-0'
            }
          >

            {query.isPending ? (
              <article
                className="surface flex h-[390px] items-center justify-center p-5"
                role="status"
              >
                <p className="text-sm text-[var(--text-muted)]">
                  Loading financial breakdown...
                </p>
              </article>
            ) : query.isError ? (
              <article className="surface p-5">
                <h3 className="font-semibold">
                  {title}
                </h3>

                <p
                  role="alert"
                  className="mt-4 text-sm text-[var(--danger)]"
                >
                  Unable to load financial breakdown.
                  If the analysis expired, run it again.
                </p>

                <button
                  type="button"
                  onClick={() => void query.refetch()}
                  className="mt-4 rounded-lg border border-[var(--border)] px-4 py-2 text-sm text-[var(--primary)]"
                >
                  Retry
                </button>
              </article>
            ) : (
              <ExposureChart
                title={title}
                items={items}
                currency={currency}
                dark={dark}
                limit={5}
              />
            )}

          </div>
        ))}

      </div>

      <p className="text-xs text-[var(--text-muted)]">
        Rankings use reconciled historical exposure.
        Monetary amounts are not combined across
        different currencies.
      </p>

    </section>
  )
}
