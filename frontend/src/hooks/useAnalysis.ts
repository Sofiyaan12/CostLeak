import {
  useMutation,
  useQuery,
} from '@tanstack/react-query'

import { api } from '../services/api'
import { queryClient } from '../services/queryClient'

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => api.health(signal),
    refetchInterval: 30_000,
  })
}

export function useDemoAnalysis() {
  return useMutation({
    mutationFn: api.analyzeDemo,

    onSuccess: (data) => {
      queryClient.setQueryData(
        ['analysis', data.analysis_id, 'overview'],
        data,
      )
    },
  })
}

export function useDatasetUpload() {
  return useMutation({
    mutationFn: api.uploadDataset,

    onSuccess: (data) => {
      queryClient.setQueryData(
        ['analysis', data.analysis_id, 'overview'],
        data,
      )
    },
  })
}

export function useOverview(id: string) {
  return useQuery({
    queryKey: ['analysis', id, 'overview'],
    queryFn: ({ signal }) => api.overview(id, signal),
    enabled: Boolean(id),
  })
}

export function useFindings(
  id: string,
  offset = 0,
  limit = 50,
) {
  return useQuery({
    queryKey: ['analysis', id, 'findings', offset, limit],
    queryFn: ({ signal }) =>
      api.findings(id, offset, limit, signal),
    enabled: Boolean(id),
  })
}

export function useSuppliers(
  id: string,
  offset = 0,
  limit = 50,
) {
  return useQuery({
    queryKey: ['analysis', id, 'suppliers', offset, limit],
    queryFn: ({ signal }) =>
      api.suppliers(id, offset, limit, signal),
    enabled: Boolean(id),
  })
}

export function useDepartments(id: string) {
  return useQuery({
    queryKey: ['analysis', id, 'departments'],
    queryFn: ({ signal }) => api.departments(id, signal),
    enabled: Boolean(id),
  })
}

export function useCategories(id: string) {
  return useQuery({
    queryKey: ['analysis', id, 'categories'],
    queryFn: ({ signal }) => api.categories(id, signal),
    enabled: Boolean(id),
  })
}

export function useCases(
  id: string,
  offset = 0,
  limit = 50,
) {
  return useQuery({
    queryKey: ['analysis', id, 'cases', offset, limit],
    queryFn: ({ signal }) =>
      api.cases(id, offset, limit, signal),
    enabled: Boolean(id),
  })
}

export function useEvidence(
  id: string,
  offset = 0,
  limit = 25,
) {
  return useQuery({
    queryKey: ['analysis', id, 'evidence', offset, limit],
    queryFn: ({ signal }) =>
      api.evidence(id, offset, limit, signal),
    enabled: Boolean(id),
  })
}

export function useAllSuppliers(id: string) {
  return useQuery({
    queryKey: ['analysis', id, 'suppliers', 'all'],
    enabled: Boolean(id),

    queryFn: async ({ signal }) => {
      const pageSize = 50
      const first = await api.suppliers(
        id, 0, pageSize, signal,
      )

      const items = [...first.items]

      while (items.length < first.total) {
        const page = await api.suppliers(
          id, items.length, pageSize, signal,
        )

        if (
          page.items.length === 0 ||
          page.total !== first.total
        ) {
          throw new Error(
            'Incomplete supplier dataset.',
          )
        }

        items.push(...page.items)
      }

      return items
    },
  })
}

export function useAllFindings(id: string) {
  return useQuery({
    queryKey: ['analysis', id, 'findings', 'all'],
    enabled: Boolean(id),

    queryFn: async ({ signal }) => {
      const pageSize = 50

      const first = await api.findings(
        id, 0, pageSize, signal,
      )

      if (first.total > 10000) {
        throw new Error(
          'This dataset requires server-side findings filtering.',
        )
      }

      const items = [...first.items]

      while (items.length < first.total) {
        const page = await api.findings(
          id, items.length, pageSize, signal,
        )

        if (
          page.items.length === 0 ||
          page.total !== first.total
        ) {
          throw new Error(
            'Incomplete financial findings collection.',
          )
        }

        items.push(...page.items)
      }

      if (
        items.length !== first.total ||
        new Set(items.map(item => item.finding_id)).size
          !== items.length
      ) {
        throw new Error('Invalid findings collection.')
      }

      return items
    },
  })
}
