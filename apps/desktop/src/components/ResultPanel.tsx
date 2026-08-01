import { useStore } from '../store'

export function ResultPanel() {
  const { fingerprint, verification, isCollecting } = useStore()

  if (isCollecting && !fingerprint) {
    return (
      <div className="card">
        <div className="card-title"><span>Verification Result</span></div>
        <div className="center" style={{ height: '200px' }}>
          <div className="muted mono">Awaiting samples...</div>
        </div>
      </div>
    )
  }

  if (!fingerprint) {
    return (
      <div className="card">
        <div className="card-title"><span>Verification Result</span></div>
        <div className="center" style={{ height: '200px', flexDirection: 'column' }}>
          <div className="muted" style={{ fontSize: '1.1538rem', fontWeight: 600 }}>No data yet</div>
          <div className="muted mono" style={{ fontSize: '0.8462rem', marginTop: '6px' }}>
            Configure endpoint and run audit
          </div>
        </div>
      </div>
    )
  }

  if (!verification) {
    return (
      <div className="card">
        <div className="card-title"><span>Verification Result</span></div>
        <div className="verdict inconclusive">
          <div className="label">Status</div>
          <div className="value">PENDING</div>
        </div>
      </div>
    )
  }

  const verdictClass = verification.verdict
  const verdictLabel = {
    match: 'GENUINE',
    mismatch: 'SUSPICIOUS',
    inconclusive: 'INCONCLUSIVE',
  }[verification.verdict]

  const comparisons = verification.details?.all_comparisons?.slice(0, 8) || []

  return (
    <div className="card">
      <div className="card-title">
        <span>Verification Result</span>
      </div>

      <div className={`verdict ${verdictClass}`}>
        <div className="label">Verdict</div>
        <div className="value">{verdictLabel}</div>
        <div className="jsd">
          JSD: <span>{verification.jsd.toFixed(4)}</span> / threshold {verification.threshold}
        </div>
        <div className="jsd" style={{ marginTop: '4px' }}>
          Confidence: <span>{(verification.confidence * 100).toFixed(1)}%</span>
        </div>
      </div>

      {verification.matched_model && verification.matched_model !== verification.claimed_model && (
        <div style={{
          padding: '10px 12px',
          background: 'var(--gold-3)',
          borderRadius: '6px',
        }}>
          <div className="mono" style={{ fontSize: '0.8462rem', fontWeight: 700, color: 'var(--ink)' }}>
            Closest match: {verification.matched_model}
          </div>
        </div>
      )}

      {comparisons.length > 0 && (
        <div>
          <div className="muted mono" style={{ fontSize: '0.7692rem', marginBottom: '4px' }}>
            Top {comparisons.length} comparisons
          </div>
          <div className="comparison-list">
            {comparisons.map((c, i) => (
              <div key={i} className="comparison-row">
                <span className="model-name">{c.model}</span>
                <span className={`jsd-val ${c.jsd <= verification.threshold ? 'match' : 'miss'}`}>
                  {c.jsd.toFixed(4)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="muted mono" style={{ fontSize: '0.7692rem' }}>
        Samples: {verification.samples_collected} | Model: {verification.claimed_model}
      </div>
    </div>
  )
}
