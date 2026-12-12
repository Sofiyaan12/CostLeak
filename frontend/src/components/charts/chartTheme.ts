export function chartTheme(dark: boolean) {
  return {
    text: dark ? '#cbd5e1' : '#475569',
    primaryText: dark ? '#f8fafc' : '#0f172a',
    grid: dark ? '#334155' : '#e2e8f0',
    tooltip: dark ? '#1e293b' : '#ffffff',
    border: dark ? '#475569' : '#cbd5e1',
    primary: dark ? '#38bdf8' : '#0284c7',
    warning: dark ? '#fbbf24' : '#b45309',
    success: dark ? '#34d399' : '#047857',
  }
}

export function compactAxis(
  value: number,
  currency: string,
): string {
  return new Intl.NumberFormat(
    currency === 'INR' ? 'en-IN' : 'en-US',
    {
      notation: 'compact',
      maximumFractionDigits: 1,
    },
  ).format(value)
}
