import {switchSnapshot} from './session'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import {
  Database,
  Play,
  ShieldCheck,
  LoaderCircle,
  Trash2,
  ArrowRight,
} from 'lucide-react'

import {
  useDemoAnalysis,
} from '../hooks/useAnalysis'

import { useActiveAnalysis } from '../hooks/useActiveAnalysis'

import ImportWizard from './ImportWizard'

export default function DatasetsPage() {
  const navigate = useNavigate()

  const {
    analysis,
    setAnalysis,
    clearAnalysis,
  } = useActiveAnalysis()

  const demo = useDemoAnalysis()
  const [importing, setImporting] = useState(false)
  const [error, setError] = useState('')
  const busy = demo.isPending || importing

  async function runDemo() {
    setError('')

    try {
      const result = await demo.mutateAsync()
      switchSnapshot(null)
      setAnalysis(result)
      demo.reset()
      navigate('/')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Demo analysis failed.',
      )
    }
  }

  return (
    <div className="space-y-6">

      <section>
        <h1 className="text-2xl font-semibold tracking-tight">
          Dataset management
        </h1>

        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Choose a CSV, Excel or Parquet file. Check the column matches before analysis.{' '}
          <Link className="underline text-[var(--primary)]" to="/help">Import guide</Link>
        </p>
      </section>

      <ImportWizard busy={busy} onBusy={setImporting} />

      <section>

        <article className="surface p-6">
          <Database
            size={30}
            className="mb-5 text-[var(--primary)]"
          />

          <h2 className="text-xl font-semibold">
            Explore demo dataset
          </h2>

          <p className="mt-3 text-sm text-[var(--text-secondary)]">
            Explore CostLeak using 10,700 synthetic
            financial transactions with deliberately
            injected expenditure anomalies.
          </p>

          <div className="mt-5 space-y-3 text-sm">
            {[
              'Duplicate payment detection',
              'Supplier overpayment analysis',
              'Statistical quantity anomalies',
              'Recurring expense analysis',
            ].map((label) => (
              <div
                key={label}
                className="flex items-center gap-2"
              >
                <ShieldCheck
                  size={16}
                  className="text-[var(--success)]"
                />
                {label}
              </div>
            ))}
          </div>

          <p className="mt-5 text-xs text-[var(--warning)]">
            Synthetic demonstration only.
            Not actual company expenditure.
          </p>

          <button
            type="button"
            disabled={busy}
            onClick={runDemo}
            className="
              mt-6 flex w-full items-center
              justify-center gap-2 rounded-lg
              bg-[var(--primary-soft)] px-4 py-3
              text-sm font-semibold text-[var(--primary)]
            "
          >
            {demo.isPending
              ? <LoaderCircle size={18} className="animate-spin" />
              : <Play size={18} />}

            {demo.isPending
              ? 'Analyzing demo...'
              : 'Run demo analysis'}
          </button>
        </article>

      </section>

      {error && (
        <div
          role="alert"
          className="
            surface p-4 text-sm text-[var(--danger)]
          "
        >
          {error}
        </div>
      )}

      <section className="surface p-6">
        <h2 className="text-lg font-semibold">
          Active analysis
        </h2>

        {analysis ? (
          <div className="mt-4 space-y-4">
            <p className="break-all font-medium">
              {analysis.dataset_name}
            </p>

            <p className="text-sm text-[var(--text-secondary)]">
              {analysis.is_demo
                ? 'Synthetic demo dataset'
                : 'Uploaded dataset'}
            </p>

            <div className="grid gap-4 sm:grid-cols-3">
              {[
                ['Transactions', analysis.transactions],
                ['Findings', analysis.findings],
                ['Cases', analysis.investigation_cases],
              ].map(([label, value]) => (
                <div key={label}>
                  <p className="text-xs text-[var(--text-muted)]">
                    {label}
                  </p>

                  <p className="mt-1 text-xl font-semibold">
                    {Number(value).toLocaleString()}
                  </p>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                disabled={busy}
                onClick={() => navigate('/')}
                className="
                  flex items-center gap-2 rounded-lg
                  bg-[var(--primary-soft)] px-4 py-2
                  text-sm text-[var(--primary)]
                "
              >
                View overview
                <ArrowRight size={16} />
              </button>

              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  clearAnalysis()
                  demo.reset()
                  setError('')
                }}
                className="
                  flex items-center gap-2 rounded-lg
                  border border-[var(--border)]
                  px-4 py-2 text-sm text-[var(--danger)]
                "
              >
                <Trash2 size={16} />
                Clear active analysis
              </button>
            </div>
          </div>
        ) : (
          <p className="mt-4 text-sm text-[var(--text-secondary)]">
            No dataset is currently active.
          </p>
        )}
      </section>

      <p className="text-xs text-[var(--text-muted)]">
        Analysis runs on the local CostLeak backend.
        Use synthetic or non-sensitive datasets during development.
      </p>

    </div>
  )
}

