import { useEffect } from 'react'
import type { ReactNode } from 'react'
import { ThemeContext } from './themeContext'

const value = { theme: 'dark' as const }

export function ThemeProvider({ children }: { children: ReactNode }) {
  useEffect(() => {
    document.documentElement.dataset.theme = 'dark'
    try { localStorage.removeItem('costleak-theme') } catch { /* Storage optional. */ }
  }, [])
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}
