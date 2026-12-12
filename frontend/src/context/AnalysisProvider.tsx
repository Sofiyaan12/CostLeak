import {
  useState,
  useCallback,
  useMemo,
} from 'react'

import type { ReactNode } from 'react'

import { AnalysisContext } from './analysisContext'
import type { AnalysisOverview } from '../types/api'
import { queryClient } from '../services/queryClient'

export function AnalysisProvider({
  children,
}: {
  children: ReactNode
}) {
  const [analysis, updateAnalysis] =
    useState<AnalysisOverview | null>(null)

  const [currency, updateCurrency] =
    useState('')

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
      if (currencies.includes(value)) {
        updateCurrency(value)
      }
    },
    [currencies],
  )

  const setAnalysis = useCallback(
    (result: AnalysisOverview) => {
      if (
        analysis &&
        analysis.analysis_id !== result.analysis_id
      ) {
        queryClient.removeQueries({
          queryKey: ['analysis', analysis.analysis_id],
        })
      }

      updateAnalysis(result)

      updateCurrency(
        result.financial_kpis[0]?.currency ?? '',
      )
    },
    [analysis],
  )

  const clearAnalysis = useCallback(() => {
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
