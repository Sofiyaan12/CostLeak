import type {
  HealthResponse,
  AnalysisOverview,
  ExposureBreakdown,
  PaginatedResponse,
  CollectionResponse,
  FinancialRecord,
  FinancialFinding,
  EvidenceResponse,
} from '../types/api'

const API_BASE = '/api/v1'

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  let response: Response

  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {
        Accept: 'application/json',
        ...options.headers,
      },
    })
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') {
      throw error
    }

    throw new ApiError(
      'Unable to connect to the CostLeak backend.',
      0,
    )
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null)

    const message =
      typeof body?.detail === 'string'
        ? body.detail
        : `Request failed (${response.status})`

    throw new ApiError(message, response.status)
  }

  return response.json() as Promise<T>
}

function analysisPath(id: string, endpoint: string) {
  return `/analysis/${encodeURIComponent(id)}/${endpoint}`
}

function pagination(offset: number, limit: number) {
  return new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  }).toString()
}

export const api = {
  workflowCases: (id: string, signal?: AbortSignal) => request<CollectionResponse<FinancialRecord>>(analysisPath(id, 'workflow/cases'), { signal }),
  inventory: (id: string, signal?: AbortSignal) => request<CollectionResponse<FinancialRecord>>(analysisPath(id, 'recurring-inventory'), { signal }),
  audit: (id: string, signal?: AbortSignal) => request<{items: FinancialRecord[]; verified: boolean}>(analysisPath(id, 'workflow/audit'), { signal }),
  workflowWrite: (id: string, caseId: string, action: 'review' | 'recovery', body: Record<string, string>) => request<FinancialRecord>(analysisPath(id, `workflow/cases/${encodeURIComponent(caseId)}/${action}`), { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) }),
  executiveReport: async (
    id: string,
    currency: string,
    signal?: AbortSignal,
  ): Promise<Blob> => {
    const query = new URLSearchParams({ currency })
    const url = `${API_BASE}${analysisPath(id, 'reports/executive')}?${query}`

    let response: Response

    try {
      response = await fetch(url, {
        signal,
        headers: { Accept: 'application/pdf' },
        cache: 'no-store',
      })
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw error
      }

      throw new ApiError('Unable to connect to the CostLeak backend.', 0)
    }

    if (!response.ok) {
      const body = await response.json().catch(() => null)

      throw new ApiError(
        typeof body?.detail === 'string'
          ? body.detail
          : `PDF generation failed (${response.status})`,
        response.status,
      )
    }

    if (!response.headers.get('content-type')?.includes('application/pdf')) {
      throw new ApiError('Invalid PDF response.', response.status)
    }

    return response.blob()
  },

  health: (signal?: AbortSignal) =>
    request<HealthResponse>('/health', { signal }),

  analyzeDemo: () =>
    request<AnalysisOverview>('/analysis/demo', {
      method: 'POST',
    }),

  uploadDataset: (file: File) => {
    const form = new FormData()
    form.append('file', file)

    return request<AnalysisOverview>('/analysis/upload', {
      method: 'POST',
      body: form,
    })
  },

  overview: (id: string, signal?: AbortSignal) =>
    request<AnalysisOverview>(
      analysisPath(id, 'overview'),
      { signal },
    ),

  findings: (
    id: string,
    offset = 0,
    limit = 50,
    signal?: AbortSignal,
  ) =>
    request<PaginatedResponse<FinancialFinding>>(
      `${analysisPath(id, 'findings')}?${pagination(offset, limit)}`,
      { signal },
    ),

  suppliers: (
    id: string,
    offset = 0,
    limit = 50,
    signal?: AbortSignal,
  ) =>
    request<PaginatedResponse<ExposureBreakdown>>(
      `${analysisPath(id, 'suppliers')}?${pagination(offset, limit)}`,
      { signal },
    ),

  departments: (id: string, signal?: AbortSignal) =>
    request<CollectionResponse<ExposureBreakdown>>(
      analysisPath(id, 'departments'),
      { signal },
    ),

  categories: (id: string, signal?: AbortSignal) =>
    request<CollectionResponse<ExposureBreakdown>>(
      analysisPath(id, 'categories'),
      { signal },
    ),

  cases: (
    id: string,
    offset = 0,
    limit = 50,
    signal?: AbortSignal,
  ) =>
    request<PaginatedResponse<FinancialRecord>>(
      `${analysisPath(id, 'cases')}?${pagination(offset, limit)}`,
      { signal },
    ),

  evidence: (
    id: string,
    offset = 0,
    limit = 25,
    signal?: AbortSignal,
  ) =>
    request<EvidenceResponse>(
      `${analysisPath(id, 'evidence')}?${pagination(offset, limit)}`,
      { signal },
    ),
}
