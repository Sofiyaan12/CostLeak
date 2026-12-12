import { useContext } from 'react'
import { AnalysisContext } from '../context/analysisContext'

export function useActiveAnalysis() {
  const context = useContext(AnalysisContext)

  if (!context) {
    throw new Error(
      'useActiveAnalysis must be used inside AnalysisProvider',
    )
  }

  return context
}
