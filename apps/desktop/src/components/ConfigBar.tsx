import { useState, useEffect } from 'react'
import { useStore } from '../store'
import { collectFingerprint, verifyFingerprint, fetchModels, listSessions, deleteSession, listAudits } from '../api'
import type { Endpoint } from '../types'

const API_BASE = 'http://127.0.0.1:8765'

export function ConfigBar() {
  const {
    baseUrl, apiKey, modelName, samplesPerCell,
    setConfig, isCollecting, setCollecting,
    setProgress, setFingerprint, setVerification,
    addLogEntry, clearLog,
    collectTotal, collectProgress, fingerprint,
    endpoints, selectedEndpointIdx,
    addEndpoint, removeEndpoint, selectEndpoint,
    modelList, setModelList, isFetchingModels, setFetchingModels,
  } = useStore()

  const [error, setError] = useState('')
  const [showAddForm, setShowAddForm] = useState(false)
  const [newEp, setNewEp] = useState<Endpoint>({ name: '', base_url: '', api_key: '' })
  const [collectParams, setCollectParams] = useState({
    temperature: 1.0,
    max_concurrent: 3,
    max_retries: 3,
    retry_base_delay: 1.0,
    threshold: 0.15,
  })
  const [pendingSession, setPendingSession] = useState<{
    session_id: string
    model_name: string
    samples_per_cell: number
    progress: number
  } | null>(null)

  // Load saved config on mount
  useEffect(() => {
    fetch(`${API_BASE}/api/config`).then(r => r.json()).then(cfg => {
      if (cfg.endpoints && cfg.endpoints.length > 0) {
        useStore.setState({ endpoints: cfg.endpoints })
        // Auto-select last used endpoint if saved
        const lastUrl = cfg.last_base_url || ''
        const idx = cfg.endpoints.findIndex((e: Endpoint) => e.base_url === lastUrl)
        const selectIdx = idx >= 0 ? idx : 0
        useStore.getState().selectEndpoint(selectIdx)
      }
      setConfig({
        modelName: cfg.last_model_name || '',
        samplesPerCell: cfg.samples_per_cell || 30,
      })
      setCollectParams({
        temperature: cfg.temperature ?? 1.0,
        max_concurrent: cfg.max_concurrent ?? 3,
        max_retries: cfg.max_retries ?? 3,
        retry_base_delay: cfg.retry_base_delay ?? 1.0,
        threshold: cfg.threshold ?? 0.15,
      })
    }).catch(() => {})

    // Check for incomplete sessions
    listSessions().then(data => {
      if (data.sessions && data.sessions.length > 0) {
        const s = data.sessions[0]
        setPendingSession({
          session_id: s.session_id,
          model_name: s.model_name,
          samples_per_cell: s.samples_per_cell,
          progress: s.progress,
        })
      }
    }).catch(() => {})
  }, [])

  // Persist endpoints whenever they change
  useEffect(() => {
    if (endpoints.length >= 0) {
      fetch(`${API_BASE}/api/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ endpoints }),
      })
    }
  }, [endpoints])

  const handleAddEndpoint = () => {
    if (!newEp.name || !newEp.base_url) {
      setError('Name and Base URL are required')
      return
    }
    addEndpoint(newEp)
    setNewEp({ name: '', base_url: '', api_key: '' })
    setShowAddForm(false)
    setError('')
  }

  const handleFetchModels = async () => {
    if (!baseUrl) {
      setError('Select or add an endpoint first')
      return
    }
    setError('')
    setFetchingModels(true)
    try {
      const result = await fetchModels({ base_url: baseUrl, api_key: apiKey })
      setModelList(result.models)
      if (result.models.length === 0) {
        setError('No models returned by endpoint')
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Fetch models failed')
    } finally {
      setFetchingModels(false)
    }
  }

  const handleResume = async () => {
    if (!pendingSession) return
    setError('')
    setCollecting(true)
    setFingerprint(null)
    setVerification(null)
    setConfig({
      modelName: pendingSession.model_name,
      samplesPerCell: pendingSession.samples_per_cell,
    })
    setProgress(0, pendingSession.samples_per_cell * 40)
    try {
      const fp = await collectFingerprint({
        base_url: baseUrl,
        api_key: apiKey,
        model_name: pendingSession.model_name,
        samples_per_cell: pendingSession.samples_per_cell,
        temperature: collectParams.temperature,
        max_concurrent: collectParams.max_concurrent,
        max_retries: collectParams.max_retries,
        retry_base_delay: collectParams.retry_base_delay,
        resume: true,
      })
      setFingerprint(fp)
      const result = await verifyFingerprint({
        endpoint_fingerprint: fp,
        claimed_model: pendingSession.model_name,
        threshold: collectParams.threshold,
      })
      setVerification(result)
      setPendingSession(null)
      listAudits().then(data => useStore.getState().setAudits(data.audits || [])).catch(() => {})
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Resume failed')
    } finally {
      setCollecting(false)
    }
  }

  const handleDismissSession = async () => {
    if (pendingSession) {
      await deleteSession(pendingSession.session_id)
      setPendingSession(null)
    }
  }

  const handleRun = async () => {
    if (!baseUrl || !modelName) {
      setError('Base URL and model name are required')
      return
    }
    setError('')
    setCollecting(true)
    setFingerprint(null)
    setVerification(null)
    setProgress(0, samplesPerCell * 40)

    // Save config
    fetch(`${API_BASE}/api/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        last_base_url: baseUrl,
        last_model_name: modelName,
        samples_per_cell: samplesPerCell,
      }),
    })

    try {
      const fp = await collectFingerprint({
        base_url: baseUrl,
        api_key: apiKey,
        model_name: modelName,
        samples_per_cell: samplesPerCell,
        temperature: collectParams.temperature,
        max_concurrent: collectParams.max_concurrent,
        max_retries: collectParams.max_retries,
        retry_base_delay: collectParams.retry_base_delay,
      })
      setFingerprint(fp)

      const result = await verifyFingerprint({
        endpoint_fingerprint: fp,
        claimed_model: modelName,
        threshold: collectParams.threshold,
      })
      setVerification(result)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Collection failed')
    } finally {
      setCollecting(false)
    }
  }

  const handleSaveFingerprint = async () => {
    if (!fingerprint) return
    await fetch(`${API_BASE}/api/references/save`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(fingerprint),
    })
    setError('Fingerprint saved to library')
  }

  const pct = collectTotal > 0 ? Math.round((collectProgress / collectTotal) * 100) : 0

  return (
    <div className="config-bar">
      {/* Resume banner for interrupted sessions */}
      {pendingSession && !isCollecting && (
        <div className="cb-resume-banner">
          <span className="cb-resume-text">
            Incomplete session found: <strong>{pendingSession.model_name}</strong> ({pendingSession.progress}% done)
          </span>
          <button className="small-btn" onClick={handleResume}>Resume</button>
          <button className="small-btn ghost" onClick={handleDismissSession}>Discard</button>
        </div>
      )}
      {/* Endpoint selector */}
      <div className="cb-group">
        <label className="cb-label">Endpoint</label>
        <select
          className="endpoint-select"
          value={selectedEndpointIdx}
          onChange={e => selectEndpoint(Number(e.target.value))}
          disabled={isCollecting}
        >
          <option value={-1}>— Select —</option>
          {endpoints.map((ep, i) => (
            <option key={i} value={i}>{ep.name}</option>
          ))}
        </select>
        <button
          className="icon-btn"
          title="Add endpoint"
          onClick={() => setShowAddForm(!showAddForm)}
          disabled={isCollecting}
        >+</button>
        {selectedEndpointIdx >= 0 && endpoints.length > 0 && (
          <button
            className="icon-btn danger"
            title="Remove endpoint"
            onClick={() => removeEndpoint(selectedEndpointIdx)}
            disabled={isCollecting}
          >×</button>
        )}
      </div>

      {/* Add endpoint inline form */}
      {showAddForm && (
        <div className="cb-add-form">
          <input
            placeholder="Name (e.g. OpenAI)"
            value={newEp.name}
            onChange={e => setNewEp({ ...newEp, name: e.target.value })}
          />
          <input
            placeholder="https://api.openai.com/v1"
            value={newEp.base_url}
            onChange={e => setNewEp({ ...newEp, base_url: e.target.value })}
          />
          <input
            type="password"
            placeholder="API Key (optional)"
            value={newEp.api_key}
            onChange={e => setNewEp({ ...newEp, api_key: e.target.value })}
          />
          <button className="small-btn" onClick={handleAddEndpoint}>Add</button>
          <button className="small-btn ghost" onClick={() => setShowAddForm(false)}>Cancel</button>
        </div>
      )}

      {/* Model selector */}
      <div className="cb-group">
        <label className="cb-label">Model</label>
        {modelList.length > 0 ? (
          <select
            className="model-select"
            value={modelName}
            onChange={e => setConfig({ modelName: e.target.value })}
            disabled={isCollecting}
          >
            <option value="">— Select model —</option>
            {modelList.map(m => (
              <option key={m} value={m}>{m}</option>
            ))}
          </select>
        ) : (
          <input
            className="model"
            placeholder="model-name"
            value={modelName}
            onChange={e => setConfig({ modelName: e.target.value })}
            disabled={isCollecting}
          />
        )}
        <button
          className="fetch-btn"
          onClick={handleFetchModels}
          disabled={isCollecting || isFetchingModels || !baseUrl}
        >
          {isFetchingModels ? 'Fetching...' : 'Fetch Models'}
        </button>
      </div>

      {/* Samples selector */}
      <div className="cb-group">
        <label className="cb-label">Samples</label>
        <select
          value={samplesPerCell}
          onChange={e => {
            const v = Number(e.target.value)
            setConfig({ samplesPerCell: v })
            fetch(`${API_BASE}/api/config`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ samples_per_cell: v }),
            })
          }}
          disabled={isCollecting}
        >
          <option value={10}>10 (quick)</option>
          <option value={30}>30 (default)</option>
          <option value={50}>50 (thorough)</option>
        </select>
      </div>

      {/* Run button */}
      <button className="primary muted-btn" onClick={handleRun} disabled={isCollecting}>
        {isCollecting ? `Running... ${pct}%` : 'Run Audit'}
      </button>

      {fingerprint && !isCollecting && (
        <button className="ghost" onClick={handleSaveFingerprint}>
          Save Fingerprint
        </button>
      )}

      {error && (
        <span className="cb-error">{error}</span>
      )}

      {isCollecting && (
        <div className="progress-bar" style={{ flex: 1, maxWidth: '200px' }}>
          <div className="fill" style={{ width: `${pct}%` }} />
        </div>
      )}
    </div>
  )
}
