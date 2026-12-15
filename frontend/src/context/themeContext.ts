import { createContext } from 'react'

export type Theme = 'dark' | 'light'

export interface ThemeContextValue {
  theme: Theme
}

export const ThemeContext =
  createContext<ThemeContextValue | null>(null)
