import { useEffect, useState } from 'react'

type BackendStatus = 'checking' | 'connected' | 'unavailable'

const messages: Record<BackendStatus, string> = {
  checking: 'Checking the backend...',
  connected: 'Backend connected',
  unavailable: 'Backend not available',
}

export default function App() {
  const [status, setStatus] = useState<BackendStatus>('checking')

  useEffect(() => {
    fetch('/api/health')
      .then((response) => setStatus(response.ok ? 'connected' : 'unavailable'))
      .catch(() => setStatus('unavailable'))
  }, [])

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-3 bg-teal-50 p-6 text-center text-slate-900">
      <h1 className="text-4xl font-bold text-teal-800">MedAlert</h1>
      <p>Medicine information and pharmacy management</p>
      <p role="status" className="font-medium">
        {messages[status]}
      </p>
    </main>
  )
}
