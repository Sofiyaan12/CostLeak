import {
  ShieldCheck,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react'

import { Link, NavLink } from 'react-router-dom'
import { navigation } from './navigation'

interface SidebarProps {
  collapsed: boolean
  onToggle: () => void
}

export function Sidebar({
  collapsed,
  onToggle,
}: SidebarProps) {
  return (
    <aside
      className={`
        sticky top-0 hidden h-screen shrink-0
        flex-col border-r
        border-[var(--border)]
        bg-[var(--sidebar)]
        md:flex
        ${collapsed ? 'w-18' : 'w-64'}
      `}
    >
      <Link to="/welcome" aria-label="CostLeak welcome page" title="Return to welcome page" className="flex h-16 items-center gap-3 px-5 no-underline transition-opacity hover:opacity-80 focus-visible:outline-2 focus-visible:outline-[var(--primary)]">
        <ShieldCheck
          size={30}
          className="shrink-0 text-[var(--primary)]"
        />

        {!collapsed && (
          <div>
            <h1 className="text-xl font-bold tracking-tight">
              CostLeak
            </h1>

            <p className="text-[11px] text-[var(--text-secondary)]">
              Financial Intelligence
            </p>
          </div>
        )}
      </Link>

      <nav
        aria-label="Main navigation"
        className="flex-1 overflow-y-auto px-3 py-5"
      >
        {!collapsed && (
          <p className="mb-3 px-3 text-[10px] font-semibold tracking-widest text-[var(--text-muted)]">
            ANALYSIS
          </p>
        )}

        <div className="space-y-1">
          {navigation.map((item) => (
            <div key={item.path}>
            {!collapsed && ['/investigations','/datasets','/system'].includes(item.path) && <p className="mt-5 mb-2 px-3 text-[10px] font-semibold tracking-widest text-[var(--text-muted)]">
              {item.path==='/investigations'?'REVIEW':item.path==='/datasets'?'DATA':'PREFERENCES'}
            </p>}
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              title={item.label}
              aria-label={item.label}
              className={({ isActive }) => `
                flex min-h-10 items-center gap-3
                rounded-lg px-3 text-sm font-medium
                ${collapsed ? 'justify-center' : ''}
                ${isActive
                  ? 'bg-[var(--primary-soft)] text-[var(--primary)]'
                  : 'text-[var(--text-secondary)] hover:bg-[var(--surface-hover)] hover:text-[var(--text-primary)]'}
              `}
            >
              <item.icon
                size={19}
                className="shrink-0"
                aria-hidden="true"
              />

              {!collapsed && (
                <span>{item.label}</span>
              )}
            </NavLink></div>
          ))}
        </div>
      </nav>

      <div className="border-t border-[var(--border)] p-3">
        <button
          type="button"
          onClick={onToggle}
          aria-label={
            collapsed
              ? 'Expand sidebar'
              : 'Collapse sidebar'
          }
          aria-expanded={!collapsed}
          className="
            flex w-full items-center justify-center
            gap-3 rounded-lg p-3 text-sm
            text-[var(--text-secondary)]
            hover:bg-[var(--surface-hover)]
          "
        >
          {collapsed
            ? <PanelLeftOpen size={19} />
            : <PanelLeftClose size={19} />}

          {!collapsed && <span>Collapse sidebar</span>}
        </button>
      </div>
    </aside>
  )
}
