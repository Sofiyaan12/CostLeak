import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'

import { queryClient } from './services/queryClient'
import { ThemeProvider } from './context/ThemeProvider'
import { AnalysisProvider } from './context/AnalysisProvider'

import './index.css'
import App from './App'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <AnalysisProvider>
          <BrowserRouter>
            <App />
          </BrowserRouter>
        </AnalysisProvider>
      </QueryClientProvider>
    </ThemeProvider>
  </StrictMode>,
)
