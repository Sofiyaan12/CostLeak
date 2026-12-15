import { useLocation, useNavigate } from 'react-router-dom'
import { ShieldCheck } from 'lucide-react'

import { useHealth } from '../../hooks/useAnalysis'
import { navigation } from './navigation'

export function Header() {
  const locationPort = window.location.port
  const health = useHealth()
  const location = useLocation()
  const navigate = useNavigate()

  const connected =
    health.isSuccess &&
    health.data.status === 'ok'

  const currentPage =
    navigation.find(
      (item) => item.path === location.pathname,
    )?.label ?? 'Workspace'

  return (
    <header
      className="
        cl-app-header sticky top-0 z-20 flex min-h-16
        flex-wrap items-center justify-between
        gap-3 border-b border-[var(--border)]
        bg-[var(--surface)] px-4 py-3 md:px-6
      "
    >
      <div className="flex items-center gap-3">
        <ShieldCheck
          size={24}
          className="text-[var(--primary)] md:hidden"
        />

        <div>
          <p className="text-xs text-[var(--text-secondary)]">
            CostLeak / Workspace
          </p>

          <h2 className="text-sm font-semibold">
            {currentPage}
          </h2>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div
          role="status"
          className="flex items-center gap-2 text-xs"
        >
          <span
            className="h-2 w-2 rounded-full"
            style={{
              background: connected
                ? 'var(--success)'
                : 'var(--warning)',
            }}
          />

          {health.isPending
            ? 'Connecting'
            : connected
              ? 'Backend connected'
              : 'Backend unavailable'}
        </div>

        {document.cookie.split('; ').includes('cl_session_'+locationPort+'_ui=1') &&
          <form action="/workspace/logout" method="post" onSubmit={()=>sessionStorage.clear()}><button type="submit">Sign out</button></form>}
      </div>

      <select
        aria-label="Navigate to workspace"
        value={
          navigation.some(
            (item) => item.path === location.pathname,
          )
            ? location.pathname
            : ''
        }
        onChange={(event) => navigate(event.target.value)}
        className="
          w-full rounded-lg border
          border-[var(--border)]
          bg-[var(--background)] p-2 text-sm md:hidden
        "
      >
        <option value="" disabled>
          Select workspace
        </option>

        {navigation.map((item) => (
          <option key={item.path} value={item.path}>
            {item.label}
          </option>
        ))}
      </select>
    </header>
  )
}
