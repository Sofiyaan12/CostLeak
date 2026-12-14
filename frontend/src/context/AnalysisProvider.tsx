import {
  useState,
  useCallback,
  useMemo,
  useEffect,
  useRef,
} from 'react'

import type { ReactNode } from 'react'

import { AnalysisContext } from './analysisContext'
import type { AnalysisOverview } from '../types/api'
import { queryClient } from '../services/queryClient'
import { api, ApiError } from '../services/api'

const SESSION_KEY = 'costleak-active-analysis-v1'

type SessionPointer = { id: string; currency: string }

function readPointer(): SessionPointer | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(SESSION_KEY) ?? 'null')
    if (saved && typeof saved.id === 'string' &&
      /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(saved.id) &&
      typeof saved.currency === 'string' && /^[A-Z]{3}$|^$/.test(saved.currency)) {
      return { id: saved.id, currency: saved.currency }
    }
  } catch {
    // Restricted or unavailable storage should not prevent analysis.
  }
  return null
}

function writePointer(pointer: SessionPointer | null) {
  try {
    if (pointer) sessionStorage.setItem(SESSION_KEY, JSON.stringify(pointer))
    else sessionStorage.removeItem(SESSION_KEY)
  } catch {
    // The current tab can still use its live analysis.
  }
}

export function AnalysisProvider({
  children,
}: {
  children: ReactNode
}) {
  const [analysis, updateAnalysis] =
    useState<AnalysisOverview | null>(null)

  const [currency, updateCurrency] =
    useState('')

  const restore = useRef<AbortController | null>(null)

  useEffect(() => {
    const saved = readPointer()
    if (!saved) return
    const request = new AbortController()
    restore.current = request
    // Retain only the pointer in the browser. Results and authorization remain
    // with the live API session; this does not persist data across server restarts.
    void api.overview(saved.id, request.signal).then((result) => {
      if (request.signal.aborted || result.analysis_id !== saved.id) return
      updateAnalysis(result)
      const next = result.financial_kpis.some(kpi => kpi.currency === saved.currency)
        ? saved.currency : result.financial_kpis[0]?.currency ?? ''
      updateCurrency(next)
      writePointer({ id: result.analysis_id, currency: next })
    }).catch((error: unknown) => {
      if (request.signal.aborted) return
      // Expired server sessions are not resurrected. A transient failure can
      // be retried on the next refresh without discarding the pointer.
      if (error instanceof ApiError && error.status === 404) writePointer(null)
    })
    return () => request.abort()
  }, [])

  const currencies = useMemo(
    () =>
      analysis?.financial_kpis.map(
        (kpi) => kpi.currency,
      ) ?? [],
    [analysis],
  )

  const selectedKPI = useMemo(
    () =>
      analysis?.financial_kpis.find(
        (kpi) => kpi.currency === currency,
      ) ?? null,
    [analysis, currency],
  )

  const setCurrency = useCallback(
    (value: string) => {
      if (analysis && currencies.includes(value)) {
        updateCurrency(value)
        writePointer({ id: analysis.analysis_id, currency: value })
      }
    },
    [analysis, currencies],
  )

  const setAnalysis = useCallback(
    (result: AnalysisOverview) => {
      restore.current?.abort()
      if (
        analysis &&
        analysis.analysis_id !== result.analysis_id
      ) {
        queryClient.removeQueries({
          queryKey: ['analysis', analysis.analysis_id],
        })
      }

      updateAnalysis(result)

      const next = result.financial_kpis[0]?.currency ?? ''
      updateCurrency(next)
      writePointer({ id: result.analysis_id, currency: next })
    },
    [analysis],
  )

  const clearAnalysis = useCallback(() => {
    restore.current?.abort()
    writePointer(null)
    if (analysis) {
      queryClient.removeQueries({
        queryKey: ['analysis', analysis.analysis_id],
      })
    }

    updateAnalysis(null)
    updateCurrency('')
  }, [analysis])

  const value = useMemo(
    () => ({
      analysis,
      analysisId: analysis?.analysis_id ?? '',
      hasAnalysis: analysis !== null,
      currency,
      currencies,
      selectedKPI,
      setCurrency,
      setAnalysis,
      clearAnalysis,
    }),
    [
      analysis,
      currency,
      currencies,
      selectedKPI,
      setCurrency,
      setAnalysis,
      clearAnalysis,
    ],
  )

  return (
    <AnalysisContext.Provider value={value}>
      {children}
    </AnalysisContext.Provider>
  )
}
