import { useState, useEffect } from 'react'
import { Outlet } from 'react-router-dom'

import { Sidebar } from './Sidebar'
import { Header } from './Header'

const STORAGE_KEY = 'costleak-sidebar-collapsed'

function getInitialState() {
  try {
    return localStorage.getItem(STORAGE_KEY) === 'true'
  } catch {
    return false
  }
}

export function AppLayout() {
  const [collapsed, setCollapsed] =
    useState(getInitialState)

  useEffect(() => {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        String(collapsed),
      )
    } catch {
      // Sidebar remains functional.
    }
  }, [collapsed])

  return (
    <div className="cl-app-shell flex min-h-screen">
      <a className="skip-link" href="#content">Skip to content</a>
      <Sidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed((value) => !value)}
      />

      <div className="min-w-0 flex-1">
        <Header />

        <main id="content" tabIndex={-1} className="cl-app-content mx-auto max-w-400 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
