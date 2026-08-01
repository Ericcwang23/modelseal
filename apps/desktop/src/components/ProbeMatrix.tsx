import { useStore } from '../store'
import type { ProbeCellInfo } from '../types'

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

// Static cell layout for display (matches paper's 10x4 grid)
const PROBE_ORDER = [
  'random_number_100', 'random_number_10', 'favorite_number',
  'random_letter', 'random_word', 'random_color',
  'favorite_color', 'random_animal', 'random_city', 'coin_flip',
]
const LANG_ORDER = ['en', 'ru', 'zh', 'ar']

export function ProbeMatrix() {
  const { fingerprint, isCollecting, verification } = useStore()

  const getCellData = (probeType: string, lang: string) => {
    const cellId = `${probeType}_${lang}`
    if (!fingerprint) return null

    const dist = fingerprint.cells[cellId]
    const count = fingerprint.sample_counts[cellId] || 0
    if (!dist || count === 0) return { count: 0, topAnswer: '', dist: {} }

    // Find top answer
    const sorted = Object.entries(dist).sort((a, b) => b[1] - a[1])
    const topAnswer = sorted[0] ? sorted[0][0] : ''

    // Check JSD status if verification exists
    let status = 'done'
    if (verification && verification.jsd_per_cell[cellId] !== undefined) {
      const jsd = verification.jsd_per_cell[cellId]
      if (jsd <= verification.threshold) status = 'match'
      else status = 'mismatch'
    }

    return { count, topAnswer, dist, status }
  }

  return (
    <div className="card">
      <div className="card-title">
        <span>Probe Matrix</span>
        <span className="muted" style={{ fontWeight: 400 }}>
          {fingerprint ? `${Object.values(fingerprint.sample_counts).reduce((a, b) => a + b, 0)} samples` : '10 tasks x 4 languages = 40 cells'}
        </span>
      </div>

      <div className="probe-matrix">
        {/* Header row */}
        <div className="header-cell"></div>
        {LANG_ORDER.map(lang => (
          <div key={lang} className="header-cell">{LANG_LABELS[lang]}</div>
        ))}

        {/* Data rows */}
        {PROBE_ORDER.map(probe => (
          <>
            <div key={`label-${probe}`} className="label-cell">{PROBE_LABELS[probe]}</div>
            {LANG_ORDER.map(lang => {
              const data = getCellData(probe, lang)
              return (
                <div
                  key={`${probe}_${lang}`}
                  className={`data-cell ${data ? data.status : ''}`}
                  title={data && data.topAnswer ? `Top: ${data.topAnswer} (${data.count} samples)` : ''}
                >
                  {data ? (
                    <>
                      <span className="count">{data.count}</span>
                      {data.topAnswer && (
                        <span className="top-answer">{data.topAnswer.slice(0, 8)}</span>
                      )}
                    </>
                  ) : (
                    <span className="muted">-</span>
                  )}
                </div>
              )
            })}
          </>
        ))}
      </div>

      {isCollecting && (
        <div className="muted" style={{ marginTop: '10px', fontSize: '11px' }}>
          Collecting samples...
        </div>
      )}
    </div>
  )
}
