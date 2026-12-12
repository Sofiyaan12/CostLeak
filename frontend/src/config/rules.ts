import type { RuleId } from '../types/api'

export const detectionRules = {
  'CL-001': {
    name: 'Duplicate payments',
    description: 'Potential repeated invoice payments.',
    scope: 'Historical',
  },

  'CL-002': {
    name: 'Supplier overpayments',
    description: 'Unit prices exceeding internal benchmarks.',
    scope: 'Historical',
  },

  'CL-003': {
    name: 'Quantity anomalies',
    description: 'Unusual purchasing quantities.',
    scope: 'Historical',
  },

  'CL-004': {
    name: 'Recurring redundancy',
    description: 'Potentially overlapping recurring expenses.',
    scope: 'Prospective',
  },
} satisfies Record<
  RuleId,
  {
    name: string
    description: string
    scope: string
  }
>

export const ruleIds = Object.keys(
  detectionRules,
) as RuleId[]
