export interface Theme {
  name: string
  description: string
  colors: Record<string, string>
  shadows: Record<string, string>
  fonts: { sans: string; mono: string }
  radius: { sm: string; md: string; lg: string }
  "border-width": string
}

export interface ProbeCellInfo {
  cell_id: string
  probe_type: string
  language: string
  prompt: string
}

export interface ProbesResponse {
  cells: ProbeCellInfo[]
  total_cells: number
  languages: string[]
  probe_types: string[]
}

export interface FingerprintData {
  model_name: string
  cells: Record<string, Record<string, number>>
  sample_counts: Record<string, number>
  metadata: Record<string, unknown>
}

export interface VerificationResultData {
  verdict: 'match' | 'mismatch' | 'inconclusive'
  claimed_model: string
  matched_model: string | null
  jsd: number
  jsd_per_cell: Record<string, number>
  threshold: number
  confidence: number
  samples_collected: number
  details: {
    avg_samples_per_cell: number
    all_comparisons: { model: string; jsd: number }[]
  }
}

export interface CollectionProgress {
  total: number
  completed: number
  failed: number
  current_cell: string
  elapsed_seconds: number
}

export interface Endpoint {
  name: string
  base_url: string
  api_key: string
}

export interface AuditSummary {
  audit_id: string
  model_name: string
  base_url: string
  status: 'completed' | 'collecting' | 'partial'
  samples_per_cell: number
  collected_samples: number
  total_expected: number
  progress: number
  verdict: string
  jsd: number
  matched_model: string
  created_at: number
  updated_at: number
}

export interface AuditData {
  audit_id: string
  model_name: string
  base_url: string
  status: string
  samples_per_cell: number
  collected_samples: number
  total_expected: number
  progress: number
  fingerprint: FingerprintData
  verification: VerificationResultData | null
  created_at: number
  updated_at: number
}
