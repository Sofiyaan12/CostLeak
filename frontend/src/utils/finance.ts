import Decimal from 'decimal.js'

export function formatCurrency(
  amount: string,
  currency: string,
  locale = 'en-IN',
): string {
  const value = new Decimal(amount)

  if (!value.isFinite()) {
    return '—'
  }

  const absolute = value.abs().toFixed(2)
  const [whole, fraction] = absolute.split('.')

  const formatter = new Intl.NumberFormat(locale, {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })

  const parts = formatter.formatToParts(
    BigInt(whole),
  )

  const formatted = parts.map((part) =>
    part.type === 'fraction' ? fraction : part.value,
  ).join('')

  return value.isNegative()
    ? `-${formatted}`
    : formatted
}

export function formatCompactCurrency(
  amount: string,
  currency: string,
): string {
  const value = new Decimal(amount)
  const absolute = value.abs()

  if (currency === 'INR') {
    if (absolute.gte(10_000_000)) {
      return `₹${value.div(10_000_000).toFixed(2)} Cr`
    }

    if (absolute.gte(100_000)) {
      return `₹${value.div(100_000).toFixed(2)} L`
    }
  }

  if (absolute.gte(1_000_000_000)) {
    return `${currency} ${value.div(1_000_000_000).toFixed(2)}B`
  }

  if (absolute.gte(1_000_000)) {
    return `${currency} ${value.div(1_000_000).toFixed(2)}M`
  }

  return formatCurrency(amount, currency)
}

export function formatPercentage(
  value: string | null,
): string {
  if (value === null) {
    return '—'
  }

  return `${new Decimal(value).toFixed(2)}%`
}

export function formatCount(value: number): string {
  return new Intl.NumberFormat('en-IN').format(value)
}

export function formatDuration(seconds: number): string {
  return seconds < 1
    ? `${Math.round(seconds * 1000)} ms`
    : `${seconds.toFixed(2)} s`
}
