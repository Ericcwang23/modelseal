import { useState, useEffect } from 'react'
import { useStore } from '../store'

const API_BASE = 'http://127.0.0.1:8765'

interface ThemeInfo {
  id: string
  name: string
  description: string
}

interface UserFingerprint {
  file: string
  model_name: string
  cells_count: number
  total_samples: number
}

interface AppConfig {
  theme: string
  samples_per_cell: number
  temperature: number
  max_concurrent: number
  max_retries: number
  retry_base_delay: number
  threshold: number
  last_base_url: string
  last_model_name: string
  font_size: number
}

export function Settings({ onClose }: { onClose: () => void }) {
  const { setTheme } = useStore()
  const [themes, setThemes] = useState<ThemeInfo[]>([])
  const [currentTheme, setCurrentTheme] = useState('default')
  const [config, setConfig] = useState<AppConfig | null>(null)
  const [dataDir, setDataDir] = useState('')
  const [userFingerprints, setUserFingerprints] = useState<UserFingerprint[]>([])
  const [tab, setTab] = useState<'theme' | 'collection' | 'data'>('theme')

  useEffect(() => {
    // Load themes
    fetch(`${API_BASE}/api/themes`).then(r => r.json()).then(data => {
      setThemes(data)
    })
    // Load config
    fetch(`${API_BASE}/api/config`).then(r => r.json()).then(data => {
      setConfig(data)
      setCurrentTheme(data.theme || 'default')
    })
    // Load data dir
    fetch(`${API_BASE}/api/data-directory`).then(r => r.json()).then(data => {
      setDataDir(data.path)
    })
    // Load user fingerprints
    loadUserFingerprints()
  }, [])

  const loadUserFingerprints = () => {
    fetch(`${API_BASE}/api/user-fingerprints`).then(r => r.json()).then(data => {
      setUserFingerprints(data.fingerprints || [])
    })
  }

  const switchTheme = async (themeId: string) => {
    setCurrentTheme(themeId)
    // Fetch the theme and inject it
    const resp = await fetch(`${API_BASE}/api/theme?theme_name=${themeId}`)
    const t = await resp.json()
    setTheme(t)
    const root = document.documentElement
    const colors = t.colors as Record<string, string>
    Object.entries(colors).forEach(([key, val]) => {
      const propName = key.startsWith('cyan') ? `--${key.replace('cyan', 'seal')}` : `--${key}`
      root.style.setProperty(propName, val)
    })
    root.style.setProperty('--font-sans', t.fonts.sans)
    root.style.setProperty('--font-mono', t.fonts.mono)
    const radius = t.radius as Record<string, string>
    Object.entries(radius).forEach(([key, val]) => {
      root.style.setProperty(`--radius-${key}`, val)
    })
    root.style.setProperty('--border-width', t['border-width'])
    // Update shadow vars
    const shadows = t.shadows as Record<string, string>
    const shadowColor = colors.border || colors.ink
    Object.entries(shadows).forEach(([key, val]) => {
      root.style.setProperty(`--shadow-${key}`, `${val} ${shadowColor}`)
    })

    // Save to config
    const newConfig = { ...(config as AppConfig), theme: themeId }
    setConfig(newConfig)
    fetch(`${API_BASE}/api/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ theme: themeId }),
    })
  }

  const saveConfig = (key: string, value: any) => {
    if (!config) return
    const newConfig = { ...(config as AppConfig), [key]: value }
    setConfig(newConfig)
    fetch(`${API_BASE}/api/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ [key]: value }),
    })
  }

  const deleteFingerprint = async (filename: string) => {
    await fetch(`${API_BASE}/api/user-fingerprints/${filename}`, { method: 'DELETE' })
    loadUserFingerprints()
  }

  return (
    <div className="settings-overlay" onClick={onClose}>
      <div className="settings-modal" onClick={e => e.stopPropagation()}>
        <div className="settings-header">
          <span className="mono" style={{ fontWeight: 800, fontSize: '1.0769rem' }}>Settings</span>
          <div className="grow" />
          <button className="ghost" onClick={onClose} style={{ padding: '4px 10px' }}>Close</button>
        </div>

        <div className="settings-tabs">
          <button className={tab === 'theme' ? 'tab active' : 'tab'} onClick={() => setTab('theme')}>Theme</button>
          <button className={tab === 'collection' ? 'tab active' : 'tab'} onClick={() => setTab('collection')}>Collection</button>
          <button className={tab === 'data' ? 'tab active' : 'tab'} onClick={() => setTab('data')}>Data</button>
        </div>

        <div className="settings-body">
          {tab === 'theme' && (
            <div className="col" style={{ gap: '10px' }}>
              {themes.map(t => (
                <div
                  key={t.id}
                  className={currentTheme === t.id ? 'theme-card active' : 'theme-card'}
                  onClick={() => switchTheme(t.id)}
                >
                  <div className="theme-info">
                    <div className="theme-name">{t.name}</div>
                    <div className="theme-desc muted">{t.description}</div>
                  </div>
                  <ThemePreview themeId={t.id} />
                </div>
              ))}
            </div>
          )}

          {tab === 'collection' && config && (
            <div className="col" style={{ gap: '14px' }}>
              <div className="setting-row">
                <label className="setting-label">Samples per cell</label>
                <select
                  value={config.samples_per_cell}
                  onChange={e => saveConfig('samples_per_cell', Number(e.target.value))}
                >
                  <option value={10}>10 (quick)</option>
                  <option value={30}>30 (default)</option>
                  <option value={50}>50 (thorough)</option>
                </select>
              </div>
              <div className="setting-row">
                <label className="setting-label">Temperature</label>
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  max="2"
                  value={config.temperature}
                  onChange={e => saveConfig('temperature', Number(e.target.value))}
                  style={{ width: '80px' }}
                />
              </div>
              <div className="setting-row">
                <label className="setting-label">Concurrent requests</label>
                <input
                  type="number"
                  min="1"
                  max="20"
                  step="1"
                  value={config.max_concurrent}
                  onChange={e => {
                    const v = Math.max(1, Math.floor(Number(e.target.value) || 1))
                    saveConfig('max_concurrent', v)
                  }}
                  style={{ width: '80px' }}
                />
              </div>
              <div className="setting-row">
                <label className="setting-label">Max retries (on 429)</label>
                <input
                  type="number"
                  min="0"
                  max="10"
                  step="1"
                  value={config.max_retries ?? 3}
                  onChange={e => {
                    const v = Math.max(0, Math.floor(Number(e.target.value) || 0))
                    saveConfig('max_retries', v)
                  }}
                  style={{ width: '80px' }}
                />
              </div>
              <div className="setting-row">
                <label className="setting-label">Retry base delay (s)</label>
                <input
                  type="number"
                  min="0.5"
                  max="30"
                  step="0.5"
                  value={config.retry_base_delay ?? 1.0}
                  onChange={e => saveConfig('retry_base_delay', Number(e.target.value))}
                  style={{ width: '80px' }}
                />
              </div>
              <div className="setting-row">
                <label className="setting-label">JSD threshold</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="1"
                  value={config.threshold}
                  onChange={e => saveConfig('threshold', Number(e.target.value))}
                  style={{ width: '80px' }}
                />
              </div>
              <div className="setting-row">
                <label className="setting-label">Font size</label>
                <input
                  type="number"
                  min="11"
                  max="20"
                  value={config.font_size}
                  onChange={e => {
                    saveConfig('font_size', Number(e.target.value))
                    document.documentElement.style.fontSize = Number(e.target.value) + 'px'
                  }}
                  style={{ width: '80px' }}
                />
              </div>
              <div className="muted mono" style={{ fontSize: '0.7692rem', marginTop: '4px' }}>
                Lower concurrency = fewer 429 errors but slower collection.
                Retries use exponential backoff: delay * 2^attempt.
                Paper default: 0.15 (40-cell), 0.18 (8-cell).
              </div>
            </div>
          )}

          {tab === 'data' && (
            <div className="col" style={{ gap: '12px' }}>
              <div>
                <div className="setting-label" style={{ marginBottom: '4px' }}>Data directory</div>
                <div className="mono" style={{ fontSize: '0.8462rem', color: 'var(--ink-2)', wordBreak: 'break-all' }}>
                  {dataDir}
                </div>
              </div>

              <div>
                <div className="setting-label" style={{ marginBottom: '6px' }}>
                  User fingerprints ({userFingerprints.length})
                </div>
                {userFingerprints.length === 0 ? (
                  <div className="muted mono" style={{ fontSize: '0.8462rem' }}>
                    No user fingerprints saved. Collect and save one from the audit result.
                  </div>
                ) : (
                  <div className="comparison-list">
                    {userFingerprints.map(fp => (
                      <div key={fp.file} className="comparison-row">
                        <span className="model-name">{fp.model_name}</span>
                        <span className="muted mono" style={{ fontSize: '0.7692rem' }}>
                          {fp.cells_count} cells / {fp.total_samples} samples
                        </span>
                        <button
                          className="ghost"
                          style={{ padding: '2px 8px', fontSize: '0.7692rem' }}
                          onClick={() => deleteFingerprint(fp.file)}
                        >
                          Delete
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="muted mono" style={{ fontSize: '0.7692rem', marginTop: '4px' }}>
                Built-in reference: 170 models from Bruckner (2026).
                User fingerprints are stored as JSON in the data directory.
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function ThemePreview({ themeId }: { themeId: string }) {
  const [theme, setTheme] = useState<any>(null)
  useEffect(() => {
    fetch(`${API_BASE}/api/theme?theme_name=${themeId}`).then(r => r.json()).then(setTheme)
  }, [themeId])

  if (!theme) return null
  const c = theme.colors
  return (
    <div className="theme-preview">
      <div style={{ background: c.paper, borderColor: c.ink }} className="swatch" />
      <div style={{ background: c.card, borderColor: c.ink }} className="swatch" />
      <div style={{ background: c.cyan, borderColor: c.ink }} className="swatch" />
      <div style={{ background: c.ink, borderColor: c.ink }} className="swatch" />
    </div>
  )
}
