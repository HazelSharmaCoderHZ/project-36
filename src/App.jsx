import { useEffect, useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

function App() {
  const [connection, setConnection] = useState({ state: 'checking', detail: 'Checking the local API…' })

  useEffect(() => {
    const controller = new AbortController()
    const timeout = window.setTimeout(() => controller.abort(), 5000)

    fetch(`${API_URL}/api/health`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error(`API returned ${response.status}`)
        const data = await response.json()
        if (data.status !== 'ok') throw new Error('API reported an unhealthy status')
        setConnection({ state: 'connected', detail: `Connected · ${data.service || 'API'} is healthy` })
      })
      .catch(() => setConnection({ state: 'disconnected', detail: 'API unavailable · start the backend to connect' }))
      .finally(() => window.clearTimeout(timeout))

    return () => {
      controller.abort()
      window.clearTimeout(timeout)
    }
  }, [])

  return (
    <main className="min-h-screen bg-white px-6 text-slate-900 sm:px-10">
      <header className="mx-auto flex max-w-6xl items-center justify-between border-b border-slate-200 py-5">
        <a className="flex items-center gap-3" href="#home" aria-label="Project 36 home">
          <span className="flex h-9 w-9 items-center justify-center rounded-md bg-slate-900 text-sm font-semibold text-white">36</span>
          <span className="text-sm font-semibold tracking-tight">Project 36</span>
        </a>
        <span className="text-xs font-medium uppercase tracking-[0.16em] text-slate-500">Early access</span>
      </header>

      <section id="home" className="mx-auto grid min-h-[calc(100vh-81px)] max-w-6xl content-center gap-14 py-16 md:grid-cols-[1.2fr_0.8fr] md:items-center">
        <div>
          <p className="mb-6 text-sm font-medium text-slate-500">Social listening, with clarity.</p>
          <h1 className="max-w-2xl text-4xl font-semibold leading-[1.12] tracking-[-0.04em] sm:text-6xl">
            Understand the conversation before it moves on.
          </h1>
          <p className="mt-6 max-w-xl text-base leading-7 text-slate-600 sm:text-lg">
            A thoughtful workspace for social media sentiment and opinion mining. Shape a post with BeforePost; find the right words with CommentPilot.
          </p>
          <div className="mt-9 flex flex-wrap gap-3">
            <span className="rounded-md border border-slate-200 px-3.5 py-2 text-sm font-medium text-slate-700">BeforePost</span>
            <span className="rounded-md border border-slate-200 px-3.5 py-2 text-sm font-medium text-slate-700">CommentPilot</span>
          </div>
        </div>

        <aside className="border-t border-slate-200 pt-5 md:ml-8" aria-live="polite">
          <p className="text-xs font-medium uppercase tracking-[0.14em] text-slate-500">Local service</p>
          <div className="mt-4 flex items-start gap-3">
            <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${connection.state === 'connected' ? 'bg-emerald-600' : connection.state === 'checking' ? 'animate-pulse bg-slate-400' : 'bg-rose-600'}`} />
            <div>
              <p className="text-sm font-medium text-slate-900">
                {connection.state === 'connected' ? 'Backend connected' : connection.state === 'checking' ? 'Checking connection' : 'Backend disconnected'}
              </p>
              <p className="mt-1 text-sm leading-6 text-slate-500">{connection.detail}</p>
            </div>
          </div>
          <p className="mt-5 border-t border-slate-100 pt-4 text-xs text-slate-400">Foundation build · API health check</p>
        </aside>
      </section>
    </main>
  )
}

export default App
