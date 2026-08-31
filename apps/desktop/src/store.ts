import { create } from 'zustand'
import type { FingerprintData, VerificationResultData, Theme, Endpoint, AuditSummary, AuditData } from './types'

type AppState = {
  // Config — single endpoint fields (for backward compat, derived from selected endpoint)
  baseUrl: string
  apiKey: string
  modelName: string
  samplesPerCell: number
  rpm: number
  setConfig: (c: Partial<Pick<AppState, 'baseUrl' | 'apiKey' | 'modelName' | 'samplesPerCell' | 'rpm'>>) => void

  // Multi-endpoint management
  endpoints: Endpoint[]
  selectedEndpointIdx: number
  modelList: string[]
  isFetchingModels: boolean
  setEndpoints: (eps: Endpoint[]) => void
  addEndpoint: (ep: Endpoint) => void
  removeEndpoint: (idx: number) => void
  selectEndpoint: (idx: number) => void
  setModelList: (models: string[]) => void
  setFetchingModels: (v: boolean) => void

  // Status
  isCollecting: boolean
  collectProgress: number
  collectTotal: number
  setCollecting: (v: boolean) => void
  setProgress: (completed: number, total: number) => void

  // Results
  fingerprint: FingerprintData | null
  verification: VerificationResultData | null
  setFingerprint: (f: FingerprintData | null) => void
  setVerification: (v: VerificationResultData | null) => void

  // Collection log (real-time)
  collectLog: string[]
  addLogEntry: (entry: string) => void
  clearLog: () => void
  totalTokens: number
  setTotalTokens: (n: number) => void

  // Audit management
  audits: AuditSummary[]
  selectedAuditId: string | null
  selectedAudit: AuditData | null
  setAudits: (a: AuditSummary[]) => void
  setSelectedAuditId: (id: string | null) => void
  setSelectedAudit: (a: AuditData | null) => void

  // Theme
  theme: Theme | null
  setTheme: (t: Theme | null) => void
}

export const useStore = create<AppState>((set, get) => ({
  baseUrl: '',
  apiKey: '',
  modelName: '',
  samplesPerCell: 30,
  rpm: 60,
  setConfig: (c) => set(c),

  endpoints: [],
  selectedEndpointIdx: -1,
  modelList: [],
  isFetchingModels: false,
  setEndpoints: (eps) => set({ endpoints: eps }),
  addEndpoint: (ep) => {
    const eps = [...get().endpoints, ep]
    set({ endpoints: eps, selectedEndpointIdx: eps.length - 1 })
    // Sync baseUrl/apiKey from newly selected endpoint
    set({ baseUrl: ep.base_url, apiKey: ep.api_key, modelList: [], modelName: '' })
  },
  removeEndpoint: (idx) => {
    const eps = get().endpoints.filter((_, i) => i !== idx)
    const wasSelected = get().selectedEndpointIdx === idx
    const newIdx = wasSelected ? (eps.length > 0 ? 0 : -1) : Math.min(get().selectedEndpointIdx, eps.length - 1)
    set({ endpoints: eps, selectedEndpointIdx: newIdx, modelList: [] })
    if (newIdx >= 0 && eps[newIdx]) {
      set({ baseUrl: eps[newIdx].base_url, apiKey: eps[newIdx].api_key, modelName: '' })
    } else {
      set({ baseUrl: '', apiKey: '', modelName: '' })
    }
  },
  selectEndpoint: (idx) => {
    const ep = get().endpoints[idx]
    set({
      selectedEndpointIdx: idx,
      modelList: [],
      baseUrl: ep ? ep.base_url : '',
      apiKey: ep ? ep.api_key : '',
      modelName: '',
    })
  },
  setModelList: (models) => set({ modelList: models }),
  setFetchingModels: (v) => set({ isFetchingModels: v }),

  isCollecting: false,
  collectProgress: 0,
  collectTotal: 0,
  setCollecting: (v) => set({ isCollecting: v }),
  setProgress: (completed, total) => set({ collectProgress: completed, collectTotal: total }),

  fingerprint: null,
  verification: null,
  setFingerprint: (f) => set({ fingerprint: f }),
  setVerification: (v) => set({ verification: v }),

  // Collection log
  collectLog: [],
  addLogEntry: (entry) => set((state) => ({ collectLog: [...state.collectLog, entry].slice(-100) })),
  clearLog: () => set({ collectLog: [] }),
  totalTokens: 0,
  setTotalTokens: (n) => set({ totalTokens: n }),

  // Audit management
  audits: [],
  selectedAuditId: null,
  selectedAudit: null,
  setAudits: (a) => set({ audits: a }),
  setSelectedAuditId: (id) => set({ selectedAuditId: id }),
  setSelectedAudit: (a) => set({ selectedAudit: a }),

  theme: null,
  setTheme: (t) => set({ theme: t }),
}))
