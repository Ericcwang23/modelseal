import { useEffect, useRef } from 'react'
import { useStore } from '../store'
import { listAudits, getAudit, deleteAudit } from '../api'

export function AuditList() {
  const { audits, setAudits, selectedAuditId, setSelectedAuditId, setSelectedAudit } = useStore()
  const mountedRef = useRef(true)

  const refresh = async () => {
    try {
      const data = await listAudits()
      if (mountedRef.current && data.audits) {
        setAudits(data.audits)
      }
    } catch (e) {
      // silent — don't clear existing audits on error
    }
  }

  useEffect(() => {
    mountedRef.current = true
    refresh()
    // Auto-refresh every 10s (catches new audits from other tabs)
    const interval = setInterval(refresh, 10000)
    return () => {
      mountedRef.current = false
      clearInterval(interval)
    }
  }, [])

  const selectAudit = async (aid: string) => {
    setSelectedAuditId(aid)
    try {
      const audit = await getAudit(aid)
      setSelectedAudit(audit)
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

  return (
    <div className="audit-list">
      <div className="audit-list-header">
        <span className="mono" style={{ fontWeight: 800, fontSize: '0.9231rem' }}>Audits</span>
        <div style={{ display: 'flex', gap: '4px' }}>
          <button className="ghost small-btn" onClick={refresh} title="Refresh">↻</button>
        </div>
      </div>
      <div className="audit-items">
        {audits.length === 0 ? (
          <div className="muted mono" style={{ fontSize: '0.7692rem', padding: '12px 8px' }}>
            No audits yet. Run a collection to create one.
          </div>
        ) : (
          audits.map(a => (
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
                <span className="muted mono">{a.collected_samples}/{a.total_expected}</span>
                <span className="muted mono">{new Date(a.created_at * 1000).toLocaleDateString()} {new Date(a.created_at * 1000).toLocaleTimeString().slice(0,5)}</span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
