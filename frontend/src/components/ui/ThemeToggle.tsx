import { Moon, Sun } from 'lucide-react'
import { useTheme } from '../../hooks/useTheme'

export function ThemeToggle() {
  const { theme, toggleTheme } = useTheme()

  const label =
    theme === 'dark'
      ? 'Switch to light mode'
      : 'Switch to dark mode'

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={label}
      title={label}
      className="
        flex h-10 w-10 items-center justify-center
        rounded-lg border
        border-[var(--border)]
        bg-[var(--surface)]
        text-[var(--text-secondary)]
        hover:bg-[var(--surface-hover)]
        hover:text-[var(--primary)]
      "
    >
      {theme === 'dark'
        ? <Sun size={19} />
        : <Moon size={19} />}
    </button>
  )
}
