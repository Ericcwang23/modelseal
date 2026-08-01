import { useEffect, useState } from "react"
import { useStore } from "./store"
import { fetchTheme, fetchProbes } from "./api"
import { ConfigBar } from "./components/ConfigBar"
import { ProbeMatrix } from "./components/ProbeMatrix"
import { ResultPanel } from "./components/ResultPanel"
import { StatusBar } from "./components/StatusBar"
import { Settings } from "./components/Settings"
import { AuditList } from "./components/AuditList"

function App() {
  const { setTheme } = useStore()
  const [showSettings, setShowSettings] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(true)

  // Load theme on mount - inject CSS custom properties from the Python sidecar
  useEffect(() => {
    fetchTheme().then(t => {
      setTheme(t)
      const root = document.documentElement
      Object.entries(t.colors).forEach(([key, val]) => {
        root.style.setProperty(key.startsWith("cyan") ? "--" + key.replace("cyan","seal") : "--" + key, val as string)
      })
      Object.entries(t.shadows).forEach(([key, val]) => {
        root.style.setProperty("--shadow-" + key, (val as string) + " var(--border)")
      })
      root.style.setProperty("--font-sans", t.fonts.sans)
      root.style.setProperty("--font-mono", t.fonts.mono)
      Object.entries(t.radius).forEach(([key, val]) => {
        root.style.setProperty("--radius-" + key, val as string)
      })
      root.style.setProperty("--border-width", t["border-width"])
    }).catch(() => {})
  }, [])

  useEffect(() => {
    fetchProbes().catch(() => {})
    // Load saved config and apply theme + font size
    fetch('http://127.0.0.1:8765/api/config').then(r => r.json()).then(cfg => {
      // Apply font size
      if (cfg.font_size) {
        document.documentElement.style.fontSize = cfg.font_size + 'px'
      }
      // Apply saved theme if not default
      if (cfg.theme && cfg.theme !== 'default') {
        fetch('http://127.0.0.1:8765/api/theme?theme_name=' + cfg.theme)
          .then(r => r.json())
          .then(t => {
            setTheme(t)
            const root = document.documentElement
            const colors = t.colors as Record<string, string>
            Object.entries(colors).forEach(([key, val]) => {
              const propName = key.startsWith('cyan') ? '--' + key.replace('cyan', 'seal') : '--' + key
              root.style.setProperty(propName, val)
            })
            root.style.setProperty('--font-sans', t.fonts.sans)
            root.style.setProperty('--font-mono', t.fonts.mono)
          })
      }
    }).catch(() => {})
  }, [])

  return (
    <div className="app">
      <header>
        <button
          className="hamburger"
          onClick={() => setSidebarOpen(!sidebarOpen)}
          title="Toggle audit panel"
        >
          <span></span><span></span><span></span>
        </button>
        <div className="brand">
          <span className="seal-mark" />
          <span>MODEL</span><span className="accent">SEAL</span>
        </div>
        <div className="grow" />
        <button className="ghost" onClick={() => setShowSettings(true)} style={{ padding: "4px 12px", fontSize: "0.8462rem" }}>Settings</button>
        <span className="muted mono" style={{ fontSize: "0.8462rem" }}>LLM Fingerprinting</span>
      </header>

      <ConfigBar />

      <main>
        {sidebarOpen && <AuditList />}
        <div className="main-content">
          <ProbeMatrix />
          <ResultPanel />
        </div>
      </main>

      <StatusBar />
      {showSettings && <Settings onClose={() => setShowSettings(false)} />}
    </div>
  )
}

export default App
