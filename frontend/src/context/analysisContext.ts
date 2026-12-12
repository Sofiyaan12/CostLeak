import { createContext } from 'react'

import type {
  AnalysisOverview,
  FinancialKPI,
} from '../types/api'

export interface AnalysisContextValue {
  analysis: AnalysisOverview | null
  analysisId: string
  hasAnalysis: boolean

  currency: string
  currencies: string[]
  selectedKPI: FinancialKPI | null

  setCurrency: (currency: string) => void
  setAnalysis: (analysis: AnalysisOverview) => void
  clearAnalysis: () => void
}

export const AnalysisContext =
  createContext<AnalysisContextValue | null>(null)
