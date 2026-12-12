import { useQuery } from '@tanstack/react-query'
import { api } from '../services/api'
import type {
  PaginatedResponse,
  FinancialRecord,
} from '../types/api'

async function collect<T>(
  fetchPage: (offset: number) => Promise<PaginatedResponse<T>>,
  key: (item: T) => string,
): Promise<T[]> {
  const first = await fetchPage(0)

  if (first.total > 10000) {
    throw new Error('Server-side filtering is required for this dataset.')
  }

  const items = [...first.items]

  while (items.length < first.total) {
    const page = await fetchPage(items.length)

    if (
      page.items.length === 0 ||
      page.total !== first.total ||
      page.offset !== items.length
    ) {
      throw new Error('Incomplete record collection.')
    }

    items.push(...page.items)
  }

  const keys = items.map(key)

  if (
    items.length !== first.total ||
    keys.some(value => !value) ||
    new Set(keys).size !== items.length
  ) {
    throw new Error('Invalid record collection.')
  }

  return items
}

export function recordText(
  item: FinancialRecord,
  key: string,
): string {
  const value = item[key]
  return typeof value === 'string' ? value : ''
}

export function useWorkspaceCases(id: string, demo = false) {
  return useQuery({
    queryKey: ['analysis', id, 'cases', 'all', demo],
    enabled: Boolean(id),
    queryFn: ({ signal }) =>
      demo ? api.workflowCases(id, signal).then(result => result.items) : collect(
        offset => api.cases(id, offset, 50, signal),
        item => recordText(item, 'case_id'),
      ),
  })
}

export function useWorkspaceEvidence(id: string) {
  return useQuery({
    queryKey: ['analysis', id, 'evidence', 'all'],
    enabled: Boolean(id),
    queryFn: ({ signal }) =>
      collect(
        offset => api.evidence(id, offset, 25, signal),
        item => recordText(item, 'finding_id'),
      ),
  })
}

export function useInventory(id: string) {
  return useQuery({queryKey: ['analysis', id, 'inventory'], enabled: Boolean(id), queryFn: ({signal}) => api.inventory(id, signal)})
}
export function useWorkflowAudit(id: string, demo: boolean) {
  return useQuery({queryKey: ['analysis', id, 'workflow-audit'], enabled: Boolean(id) && demo, queryFn: ({signal}) => api.audit(id, signal)})
}
