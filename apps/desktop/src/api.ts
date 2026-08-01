import type { Theme, ProbesResponse, FingerprintData, VerificationResultData } from "./types"
const API_BASE = 'http://127.0.0.1:8765'

export async function fetchTheme(themeName?: string): Promise<Theme> {
  const url = themeName ? `${API_BASE}/api/theme?theme_name=${themeName}` : `${API_BASE}/api/theme`
  const resp = await fetch(url)
  return resp.json()
}

export async function fetchProbes(): Promise<ProbesResponse> {
  const resp = await fetch(`${API_BASE}/api/probes`)
  return resp.json()
}

export async function collectFingerprint(req: {
  base_url: string
  api_key: string
  model_name: string
  samples_per_cell: number
  temperature?: number
  max_concurrent?: number
  max_retries?: number
  retry_base_delay?: number
  resume?: boolean
}): Promise<FingerprintData> {
  const resp = await fetch(`${API_BASE}/api/collect`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
  if (!resp.ok) throw new Error(`Collect failed: ${resp.statusText}`)
  return resp.json()
}

export async function verifyFingerprint(req: {
  endpoint_fingerprint: FingerprintData
  claimed_model: string
  threshold: number
}): Promise<VerificationResultData> {
  const resp = await fetch(`${API_BASE}/api/verify`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
  if (!resp.ok) throw new Error(`Verify failed: ${resp.statusText}`)
  return resp.json()
}

export async function fetchReferences(): Promise<{ references: { model_name: string; source: string }[]; total: number }> {
  const resp = await fetch(`${API_BASE}/api/references`)
  return resp.json()
}

export async function checkHealth(): Promise<boolean> {
  try {
    const resp = await fetch(`${API_BASE}/api/health`)
    return resp.ok
  } catch {
    return false
  }
}

export async function fetchModels(req: {
  base_url: string
  api_key: string
}): Promise<{ models: string[]; count: number }> {
  const resp = await fetch(`${API_BASE}/api/models`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}))
    throw new Error(err.detail || `Fetch models failed: ${resp.statusText}`)
  }
  return resp.json()
}

export async function listSessions(): Promise<{
  sessions: {
    session_id: string
    model_name: string
    base_url: string
    samples_per_cell: number
    collected_samples: number
    collected_cells: number
    expected_total: number
    progress: number
    started_at: number
  }[]
}> {
  const resp = await fetch(`${API_BASE}/api/sessions`)
  return resp.json()
}

export async function deleteSession(sid: string): Promise<boolean> {
  const resp = await fetch(`${API_BASE}/api/sessions/${sid}`, { method: 'DELETE' })
  return resp.ok
}
