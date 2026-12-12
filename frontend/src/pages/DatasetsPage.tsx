import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import {
  Database,
  Upload,
  Play,
  FileText,
  ShieldCheck,
  LoaderCircle,
  Trash2,
  ArrowRight,
} from 'lucide-react'

import {
  useDemoAnalysis,
  useDatasetUpload,
} from '../hooks/useAnalysis'

import { useActiveAnalysis } from '../hooks/useActiveAnalysis'

const MAX_FILE_SIZE = 25 * 1024 * 1024

export default function DatasetsPage() {
  const navigate = useNavigate()

  const {
    analysis,
    setAnalysis,
    clearAnalysis,
  } = useActiveAnalysis()

  const demo = useDemoAnalysis()
  const upload = useDatasetUpload()

  const [file, setFile] = useState<File | null>(null)
  const [error, setError] = useState('')

  const busy = demo.isPending || upload.isPending

  function selectFile(selected: File | null) {
    setError('')
    setFile(null)

    if (!selected) return

    if (!selected.name.toLowerCase().endsWith('.csv')) {
      setError('Please select a CSV transaction file.')
      return
    }

    if (selected.size === 0) {
      setError('The selected file is empty.')
      return
    }

    if (selected.size > MAX_FILE_SIZE) {
      setError('The maximum file size is 25 MB.')
      return
    }

    setFile(selected)
  }

  async function runDemo() {
    setError('')

    try {
      const result = await demo.mutateAsync()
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

  async function runUpload() {
    if (!file) return

    setError('')

    try {
      const result = await upload.mutateAsync(file)
      setAnalysis(result)
      upload.reset()
      setFile(null)
      navigate('/')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Dataset analysis failed.',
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
          Load transaction data and initiate financial analysis.
        </p>
      </section>

      <section className="grid gap-5 lg:grid-cols-2">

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

        <article className="surface p-6">
          <Upload
            size={30}
            className="mb-5 text-[var(--primary)]"
          />

          <h2 className="text-xl font-semibold">
            Upload transactions
          </h2>

          <p className="mt-3 text-sm text-[var(--text-secondary)]">
            Select a CSV file that follows the
            CostLeak transaction schema.
          </p>

          <div className="
            mt-5 rounded-xl border border-dashed
            border-[var(--border)] p-6 text-center
          ">
            <FileText
              size={30}
              className="mx-auto mb-3 text-[var(--text-secondary)]"
            />

            <label
              htmlFor="dataset-file"
              className="block text-sm font-medium"
            >
              Select transaction file
            </label>

            <input
              id="dataset-file"
              type="file"
              accept=".csv,text/csv"
              disabled={busy}
              onChange={(event) => {
                selectFile(
                  event.target.files?.[0] ?? null,
                )
                event.target.value = ''
              }}
              className="
                mt-4 w-full text-sm
                text-[var(--text-secondary)]
                file:mr-3 file:rounded-lg
                file:border-0
                file:bg-[var(--primary-soft)]
                file:px-3 file:py-2
                file:text-[var(--primary)]
              "
            />

            <p className="mt-3 text-xs text-[var(--text-muted)]">
              CSV only · Maximum 25 MB
            </p>
          </div>

          {file && (
            <div className="
              mt-4 flex items-center gap-3
              rounded-lg bg-[var(--background)] p-3
            ">
              <FileText
                size={20}
                className="shrink-0 text-[var(--primary)]"
              />

              <div className="min-w-0 flex-1">
                <p className="truncate text-sm">
                  {file.name}
                </p>

                <p className="text-xs text-[var(--text-muted)]">
                  {(file.size / 1024).toFixed(1)} KB
                </p>
              </div>

              <button
                type="button"
                disabled={busy}
                aria-label="Remove selected file"
                onClick={() => setFile(null)}
              >
                <Trash2 size={17} />
              </button>
            </div>
          )}

          <button
            type="button"
            disabled={!file || busy}
            onClick={runUpload}
            className="
              mt-6 flex w-full items-center
              justify-center gap-2 rounded-lg
              bg-[var(--primary-soft)] px-4 py-3
              text-sm font-semibold text-[var(--primary)]
            "
          >
            {upload.isPending
              ? <LoaderCircle size={18} className="animate-spin" />
              : <Upload size={18} />}

            {upload.isPending
              ? 'Analyzing transactions...'
              : 'Analyze dataset'}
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
                  upload.reset()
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
