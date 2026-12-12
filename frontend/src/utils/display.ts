import Decimal from 'decimal.js'

export function displayMoney(
  value: string | null | undefined,
  currency: string,
): string {
  if (value == null || !currency) return '—'

  try {
    const amount = new Decimal(value)

    if (!amount.isFinite()) return '—'

    const [whole, fraction] = amount
      .toFixed(2)
      .split('.')

    const negative = whole.startsWith('-')
    const digits = negative ? whole.slice(1) : whole

    let grouped: string

    if (currency === 'INR' && digits.length > 3) {
      const lastThree = digits.slice(-3)
      const remaining = digits.slice(0, -3)

      grouped =
        remaining.replace(
          /\B(?=(\d{2})+(?!\d))/g,
          ',',
        ) + ',' + lastThree
    } else {
      grouped = digits.replace(
        /\B(?=(\d{3})+(?!\d))/g,
        ',',
      )
    }

    const prefix = currency === 'INR'
      ? '₹'
      : `${currency} `

    return `${negative ? '-' : ''}${prefix}${grouped}.${fraction}`
  } catch {
    return '—'
  }
}

export function displayPercent(
  value: string | null | undefined,
): string {
  if (value == null) return '—'

  try {
    const amount = new Decimal(value)

    return amount.isFinite()
      ? `${amount.toFixed(2)}%`
      : '—'
  } catch {
    return '—'
  }
}

export function displayCount(
  value: number | null | undefined,
): string {
  return value == null
    ? '—'
    : value.toLocaleString('en-IN')
}
