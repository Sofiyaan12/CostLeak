import {
  useState,
  useEffect,
  useCallback,
  useMemo,
} from 'react'

import type { ReactNode } from 'react'
import { ThemeContext } from './themeContext'
import type { Theme } from './themeContext'

const STORAGE_KEY = 'costleak-theme'

function getInitialTheme(): Theme {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)

    return saved === 'light' ? 'light' : 'dark'
  } catch {
    return 'dark'
  }
}

export function ThemeProvider({
  children,
}: {
  children: ReactNode
}) {
  const [theme, setTheme] =
    useState<Theme>(getInitialTheme)

  useEffect(() => {
    document.documentElement.dataset.theme = theme

    try {
      localStorage.setItem(STORAGE_KEY, theme)
    } catch {
      // Theme remains usable without local storage.
    }
  }, [theme])

  const toggleTheme = useCallback(() => {
    setTheme((current) =>
      current === 'dark' ? 'light' : 'dark',
    )
  }, [])

  const value = useMemo(
    () => ({ theme, setTheme, toggleTheme }),
    [theme, toggleTheme],
  )

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  )
}
