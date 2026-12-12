import { useId } from 'react'
import { ChevronDown, Wallet } from 'lucide-react'
import { useActiveAnalysis } from '../../hooks/useActiveAnalysis'

export function CurrencySelector() {
  const id = useId()

  const {
    currency,
    currencies,
    setCurrency,
  } = useActiveAnalysis()

  if (currencies.length === 0) return null

  return (
    <div className="cl-currency">
      <label htmlFor={id} className="cl-currency-label">
        Currency
      </label>

      <div className="cl-currency-field">
        <Wallet
          size={16}
          className="cl-currency-icon"
          aria-hidden="true"
        />

        <select
          id={id}
          value={currency}
          onChange={event =>
            setCurrency(event.target.value)
          }
          className="cl-control cl-currency-select"
        >
          {currencies.map(item => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>

        <ChevronDown
          size={15}
          className="cl-currency-arrow"
          aria-hidden="true"
        />
      </div>
    </div>
  )
}
