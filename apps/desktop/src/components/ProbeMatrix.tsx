import { useStore } from '../store'

const LANG_LABELS: Record<string, string> = {
  en: 'EN', ru: 'RU', zh: 'ZH', ar: 'AR',
}

const PROBE_LABELS: Record<string, string> = {
  random_number_100: 'Num 1-100',
  random_number_10: 'Num 1-10',
  favorite_number: 'Fav Num',
  random_letter: 'Letter',
  random_word: 'Word',
  random_color: 'Color',
  favorite_color: 'Fav Color',
  random_animal: 'Animal',
  random_city: 'City',
  coin_flip: 'Coin',
}

const PROBE_ORDER = [
  'random_number_100', 'random_number_10', 'favorite_number',
  'random_letter', 'random_word', 'random_color',
  'favorite_color', 'random_animal', 'random_city', 'coin_flip',
]
const LANG_ORDER = ['en', 'ru', 'zh', 'ar']

export function ProbeMatrix() {
  const { fingerprint, isCollecting, verification, collectLog, totalTokens } = useStore()

  const getCellData = (probeType: string, lang: string) => {
    const cellId = `${probeType}_${lang}`
    if (!fingerprint) return null

    const dist = fingerprint.cells[cellId]
    const count = fingerprint.sample_counts[cellId] || 0
    if (!dist || count === 0) return { count: 0, top3: [] as [string, number][], status: 'empty' }

    const sorted = Object.entries(dist).sort((a, b) => b[1] - a[1])
    const top3 = sorted.slice(0, 3)

    let status = 'done'
    if (verification && verification.jsd_per_cell[cellId] !== undefined) {
      const jsd = verification.jsd_per_cell[cellId]
      if (jsd <= verification.threshold) status = 'match'
      else status = 'mismatch'
    }

    return { count, top3, status }
  }

  return (
    <div className="card probe-matrix-card">
      <div className="card-title">
        <span>Probe Matrix</span>
        <span className="muted" style={{ fontWeight: 400 }}>
          {fingerprint ? `${Object.values(fingerprint.sample_counts).reduce((a, b) => a + b, 0)} samples` : '10 tasks × 4 languages = 40 cells'}
        </span>
      </div>

      <div className="probe-matrix-grid">
        {/* Header row */}
        <div className="pm-corner"></div>
        {LANG_ORDER.map(lang => (
          <div key={lang} className={`pm-header pm-lang-${lang}`}>{LANG_LABELS[lang]}</div>
        ))}

        {/* Data rows */}
        {PROBE_ORDER.map(probe => (
          <div key={`row-${probe}`} className="pm-row">
            <div className="pm-label">{PROBE_LABELS[probe]}</div>
            {LANG_ORDER.map(lang => {
              const data = getCellData(probe, lang)
              if (!data || data.count === 0) {
                return (
                  <div key={`${probe}_${lang}`} className="pm-cell empty">
                    <span className="pm-dash">—</span>
                  </div>
                )
              }
              return (
                <div
                  key={`${probe}_${lang}`}
                  className={`pm-cell ${data.status}`}
                  title={`n=${data.count} • ${data.top3.map(([k,v]) => `${k}:${(v*100).toFixed(0)}%`).join('  ')}`}
                >
                  {data.top3.map(([answer, prob], i) => (
                    <div key={i} className="pm-answer-row">
                      <span className="pm-answer">{answer.length > 12 ? answer.slice(0, 10) + '…' : answer}</span>
                      <span className="pm-prob">{(prob * 100).toFixed(0)}%</span>
                    </div>
                  ))}
                </div>
              )
            })}
          </div>
        ))}
      </div>

      {isCollecting && (
        <div className="collect-log">
          {collectLog.length === 0 ? (
            <div className="muted" style={{ fontSize: '0.8462rem' }}>Collecting samples...</div>
          ) : (
            <div className="log-entries">
              {collectLog.slice(-12).map((entry, i) => (
                <div key={i} className="log-entry">{entry}</div>
              ))}
            </div>
          )}
        </div>
      )}
      {isCollecting && totalTokens > 0 && (
        <div className="muted mono" style={{ marginTop: '0.3846rem', fontSize: '0.6923rem', textAlign: 'right' }}>
          Total tokens: {totalTokens.toLocaleString()}
        </div>
      )}
    </div>
  )
}
