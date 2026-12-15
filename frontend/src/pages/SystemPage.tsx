import {
  Activity,
  Database,
  Monitor,
} from 'lucide-react'

import Operations from './Operations'
import { useHealth } from '../hooks/useAnalysis'

export default function SystemPage() {
  const health = useHealth()

  const connected =
    health.isSuccess &&
    health.data.status === 'ok'

  const metrics = [
    {
      label: 'Financial engine',
      value: health.isPending
        ? 'Connecting'
        : connected ? 'Operational' : 'Unavailable',
      icon: Activity,
    },
    {
      label: 'API version',
      value: health.data?.api_version ?? '—',
      icon: Database,
    },
    {
      label: 'Execution environment',
      value: health.data?.execution_mode ?? 'Unknown',
      icon: Monitor,
    },
  ]

  return (
    <div className="space-y-6">
      <section>
        <h1 className="text-2xl font-semibold tracking-tight">
          System information
        </h1>

        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Monitor backend connectivity, runtime
          information and installed dependencies.
        </p>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        {metrics.map((metric) => (
          <article
            key={metric.label}
            className="surface p-5"
          >
            <metric.icon
              className="mb-4 text-[var(--primary)]"
            />

            <p className="text-sm text-[var(--text-secondary)]">
              {metric.label}
            </p>

            <h2 className="mt-2 text-xl font-semibold capitalize">
              {metric.value}
            </h2>
          </article>
        ))}
      </section>

      <section className="surface p-6">
        <h2 className="text-lg font-semibold">
          Application details
        </h2>

        <div className="mt-4 divide-y divide-[var(--border)]">
          {[
            ['Application', health.data?.application],
            ['Version', health.data?.version],
            ['Python', health.data?.python_version],
            ['Developer', 'Mohammed Sofiyaan'],
            ['License', 'Apache 2.0'],
            ['Distribution', 'Open source'],
            ...Object.entries(
              health.data?.dependencies ?? {},
            ),
          ].map(([name, value]) => (
            <div
              key={name}
              className="flex justify-between py-3 text-sm"
            >
              <span className="text-[var(--text-secondary)]">
                {name}
              </span>

              <span className="font-mono">
                {value ?? '—'}
              </span>
            </div>
          ))}
        </div>

        {health.isError && (
          <p role="alert" className="mt-4 text-[var(--danger)]">
            {health.error.message}
          </p>
        )}
      </section>

      <Operations />
      <footer className="text-xs text-[var(--text-muted)]">
        CostLeak · Local financial intelligence
      </footer>
    </div>
  )
}
