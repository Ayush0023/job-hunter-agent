import { useEffect, useState } from 'react'
import { CheckCircle2, Cpu, Loader2, Plug, XCircle } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'
import { Skeleton } from '../components/Common'

const inUse = (status, id) => !!status && (status.provider === id ||
  (id === 'auto' && (status.provider.includes('+') || status.provider === 'pollinations')))

const PROVIDERS = [
  ['auto', 'Auto (default)', 'Groq if a key is set, then free Pollinations, then offline. Never stops.', 'LLM_PROVIDER=auto\nGROQ_API_KEY=optional-free-key'],
  ['gemini', 'Google Gemini', 'Free key from Google AI Studio', 'LLM_PROVIDER=gemini\nGEMINI_API_KEY=your-key-here'],
  ['groq', 'Groq', 'Free, very fast Llama models', 'LLM_PROVIDER=groq\nGROQ_API_KEY=your-key-here'],
  ['ollama', 'Ollama', 'Runs on your own laptop, no key', 'LLM_PROVIDER=ollama\nLLM_MODEL=llama3.2'],
  ['offline', 'Offline', 'No AI: rules and templates only', 'LLM_PROVIDER=offline'],
]

function ErrorBox({ error }) {
  return (
    <div className="alert error stack" style={{ gap: 6 }}>
      <strong>{error.message}</strong>
      {error.hint && <div>{error.hint}</div>}
      {error.code && <div className="small">Code: <span className="kbd">{error.code}</span></div>}
    </div>
  )
}

export default function Settings() {
  const { theme, toggleTheme } = useApp()
  const [status, setStatus] = useState(null)
  const [test, setTest] = useState(null)
  const [busy, setBusy] = useState(false)
  const [loadError, setLoadError] = useState('')

  useEffect(() => { api.llmStatus().then(setStatus).catch((e) => setLoadError(e.message)) }, [])

  const run = async () => {
    setBusy(true); setTest(null)
    try { setTest(await api.llmTest()) } catch (e) { setTest({ ok: false, error: { message: e.message } }) } finally { setBusy(false) }
  }

  return (
    <>
      <header className="page-head"><div><div className="sub">Keys live only in backend/.env on your computer</div><h1>AI settings</h1></div></header>

      <section className="grid-2" style={{ alignItems: 'start' }}>
        <div className="stack" style={{ gap: 16 }}>
          <div className="card stack" style={{ gap: 14 }}>
            <h3 className="row"><Cpu size={18} />Current AI</h3>
            {loadError ? <div className="alert error">{loadError}</div> : !status ? <Skeleton height={90} /> : (
              <>
                <div className="grid-2" style={{ gap: 12 }}>
                  <div><div className="muted small">Provider</div><div style={{ fontWeight: 600, textTransform: 'capitalize' }}>{status.provider}</div></div>
                  <div><div className="muted small">Model</div><div style={{ fontWeight: 600 }}>{status.model || 'auto'}</div></div>
                  <div><div className="muted small">Embeddings</div><div style={{ fontWeight: 600 }}>{status.embedding}</div></div>
                  <div><div className="muted small">Status</div>
                    <div className="row" style={{ gap: 6, fontWeight: 600, color: status.available ? 'var(--good)' : 'var(--fair)' }}>
                      {status.available ? <CheckCircle2 size={16} /> : <XCircle size={16} />}{status.available ? 'Configured' : 'Not active'}
                    </div>
                  </div>
                </div>
                {status.error && <ErrorBox error={status.error} />}
              </>
            )}
            <button className="btn primary" onClick={run} disabled={busy}>{busy ? <Loader2 size={16} className="spin" /> : <Plug size={16} />}Test AI connection</button>
            {test && (test.ok
              ? <div className="alert ok">Working. {test.provider} ({test.model}) replied “{test.answer}”.</div>
              : <ErrorBox error={test.error} />)}
          </div>

          <div className="card row" style={{ justifyContent: 'space-between' }}>
            <div><h3>Appearance</h3><div className="muted small">Currently {theme} mode</div></div>
            <div className="segmented" role="radiogroup" aria-label="Theme">
              {['dark', 'light'].map((t) => (
                <button key={t} role="radio" aria-checked={theme === t} className={theme === t ? 'on' : ''} onClick={() => theme !== t && toggleTheme()} style={{ textTransform: 'capitalize' }}>{t}</button>
              ))}
            </div>
          </div>
        </div>

        <div className="card stack" style={{ gap: 14 }}>
          <h3>Switch AI provider</h3>
          <div className="muted small">Edit <span className="kbd">backend/.env</span>, then restart the backend. Never share or commit this file.</div>
          {PROVIDERS.map(([id, name, note, env]) => (
            <div key={id} className="card" style={{ padding: 14, borderColor: inUse(status, id) ? 'var(--accent)' : undefined }}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <div><strong>{name}</strong><div className="muted small">{note}</div></div>
                {inUse(status, id) && <span className="badge strong">In use</span>}
              </div>
              <pre className="kbd pre" style={{ display: 'block', marginTop: 10, padding: 10 }}>{env}</pre>
            </div>
          ))}
        </div>
      </section>
    </>
  )
}
