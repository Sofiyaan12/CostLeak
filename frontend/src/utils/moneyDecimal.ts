import Decimal from 'decimal.js'

// Keep Decimal(38, 2) API amounts exact when summing up to 100,000 items,
// with guard digits for ratios. Do not change the global Decimal constructor.
export default Decimal.clone({ precision: 48 })
