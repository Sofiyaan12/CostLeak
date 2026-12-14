import assert from 'node:assert/strict'
import test from 'node:test'
import Decimal from '../src/utils/moneyDecimal.ts'

test('two supported high-value records preserve the last cent of UI totals', () => {
  const records = ['900000000000000000.01', '900000000000000000.01']
  assert.equal(records.reduce((sum, v) => sum.plus(v), new Decimal(0)).toFixed(2),
    '1800000000000000000.02')
})

test('ordinary cent math and a signed balance remain exact', () => {
  assert.equal(new Decimal('100.11').plus('20.22').minus('120.34').toFixed(2), '-0.01')
})
