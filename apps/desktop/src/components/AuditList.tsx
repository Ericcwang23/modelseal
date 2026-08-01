import { useEffect, useState } from 'react'
import { useStore } from '../store'
import { listAudits, getAudit, deleteAudit } from '../api'
import type { AuditSummary } from '../types'

const API_BASE = 'http://127.0.0.1:8765'

export function AuditList() {
  const { audits, setAudits, selectedAuditId, setSelectedAuditId, setSelectedAudit } = useStore()
  const [loading, setLoading] = useState(false)

  const refresh = async () => {
    setLoading(true)
    try {
      const data = await listAudits()
      setAudits(data.audits || [])
    } catch (e) {
      // silent
    }
    setLoading(false)
  }

  useEffect(() => {
    refresh()
  }, [])

  const selectAudit = async (aid: string) => {
    setSelectedAuditId(aid)
    try {
      const audit = await getAudit(aid)
      setSelectedAudit(audit)
      // Load fingerprint + verification into store for ResultPanel
      const { setFingerprint, setVerification } = useStore.getState()
      setFingerprint(audit.fingerprint || null)
      setVerification(audit.verification || null)
    } catch (e) {
      setSelectedAudit(null)
    }
  }

  const removeAudit = async (aid: string, e: React.MouseEvent) => {
    e.stopPropagation()
    await deleteAudit(aid)
    if (selectedAuditId === aid) {
      setSelectedAuditId(null)
      setSelectedAudit(null)
      const { setFingerprint, setVerification } = useStore.getState()
      setFingerprint(null)
      setVerification(null)
    }
    refresh()
  }

  if (audits.length === 0 && !loading) {
    return (
      <div className="audit-list">
        <div className="audit-list-header">
          <span className="mono" style={{ fontWeight: 800, fontSize: '12px' }}>Audits</span>
          <button className="ghost" onClick={refresh} style={{ padding: '2px 8px', fontSize: '10px' }}>Refresh</button>
        </div>
        <div className="muted mono" style={{ fontSize: '10px', padding: '12px 8px' }}>
          No audits yet. Run a collection to create one.
        </div>
      </div>
    )
  }

  return (
    <div className="audit-list">
      <div className="audit-list-header">
        <span className="mono" style={{ fontWeight: 800, fontSize: '12px' }}>Audits ({audits.length})</span>
        <button className="ghost" onClick={refresh} style={{ padding: '2px 8px', fontSize: '10px' }}>Refresh</button>
      </div>
      <div className="audit-items">
        {audits.map(a => (
          <div
            key={a.audit_id}
            className={selectedAuditId === a.audit_id ? 'audit-item active' : 'audit-item'}
            onClick={() => selectAudit(a.audit_id)}
          >
            <div className="audit-item-top">
              <span className="audit-model">{a.model_name}</span>
              <button
                className="ghost audit-del"
                onClick={(e) => removeAudit(a.audit_id, e)}
                title="Delete audit"
              >×</button>
            </div>
            <div className="audit-item-meta">
              <span className={`audit-verdict ${a.verdict}`}>{a.verdict || 'pending'}</span>
              {a.jsd > 0 && <span className="muted mono">JSD {a.jsd.toFixed(4)}</span>}
            </div>
            <div className="audit-item-stats">
              <span className="muted mono">{a.collected_samples}/{a.total_expected} samples</span>
              <span className="muted mono">{new Date(a.created_at * 1000).toLocaleString()}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
