export interface HealthResponse {
  status: string
  application: string
  version: string
  api_version: string
  execution_mode: string
  python_version: string
  dependencies: Record<string, string>
}

export interface FinancialKPI {
  currency: string
  total_paid_spend: string
  paid_transactions: number
  affected_transactions: number
  raw_exposure: string
  reconciled_exposure: string
  overlap_adjustment: string
  annualized_review_exposure: string
  exposure_rate_pct: string | null
  affected_transaction_rate_pct: string | null
}

export interface AnalysisOverview {
  analysis_id: string
  dataset_name: string
  is_demo: boolean
  transactions: number
  findings: number
  investigation_cases: number
  evidence_records: number
  evidence_verified: boolean
  execution_time: number
  financial_kpis: FinancialKPI[]
}

export interface ExposureBreakdown {
  entity_id: string
  entity_name: string
  currency: string
  paid_spend: string
  paid_transactions: number
  affected_transactions: number
  reconciled_exposure: string
  exposure_rate_pct: string | null
}

export interface PaginatedResponse<T> {
  total: number
  offset: number
  limit: number
  items: T[]
}

export interface CollectionResponse<T> {
  items: T[]
}

export type FinancialRecord = Record<string, unknown>

export interface EvidenceResponse
  extends PaginatedResponse<FinancialRecord> {
  dataset_hash: string
  registry_hash: string
  verified: boolean
}

export type RuleId =
  | 'CL-001'
  | 'CL-002'
  | 'CL-003'
  | 'CL-004'

export interface FinancialFinding {
  finding_id: string
  dataset_id: string
  rule_id: RuleId
  exposure_type: string
  entity_ids: string[]
  transaction_ids: string[]
  currency: string
  estimated_exposure: string
  description: string
  evidence_reference: string
  review_status: string
}
