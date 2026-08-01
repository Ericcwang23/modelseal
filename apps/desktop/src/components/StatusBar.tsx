import { useEffect, useState } from 'react'
import { checkHealth } from '../api'

export function StatusBar() {
  const [healthy, setHealthy] = useState(false)

  useEffect(() => {
    const check = () => {
      checkHealth().then(setHealthy)
    }
    check()
    const interval = setInterval(check, 5000)
    return () => clearInterval(interval)
  }, [])

  return (
    <footer>
      <div className={`status-dot ${healthy ? 'ok' : 'error'}`} />
      <span>{healthy ? 'Sidecar connected' : 'Sidecar offline'}</span>
      <div className="grow" />
      <span>ModelSeal v0.1.0</span>
    </footer>
  )
}
