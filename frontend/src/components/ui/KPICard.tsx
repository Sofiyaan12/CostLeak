import type { LucideIcon } from 'lucide-react'

interface KPICardProps {
  label: string
  value: string
  description: string
  icon: LucideIcon
  tone?: 'default' | 'warning' | 'success'
}

export function KPICard({
  label,
  value,
  description,
  icon: Icon,
  tone = 'default',
}: KPICardProps) {
  const color =
    tone === 'warning'
      ? 'var(--warning)'
      : tone === 'success'
        ? 'var(--success)'
        : 'var(--text-primary)'

  return (
    <article className="surface metric min-w-0 p-5">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm text-[var(--text-secondary)]">
          {label}
        </p>

        <Icon
          size={19}
          className="shrink-0 text-[var(--primary)]"
          aria-hidden="true"
        />
      </div>

      <p
        className="financial-value mt-4 break-words text-2xl font-semibold"
        style={{ color }}
      >
        {value}
      </p>

      <p className="mt-2 text-xs leading-relaxed text-[var(--text-muted)]">
        {description}
      </p>
    </article>
  )
}
