import { useState } from 'react'
import { Globe, Loader2, Plus } from 'lucide-react'
import { Modal } from './Overlay'
import { Field } from './Common'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'

const SOURCES = [
  ['remotive', 'Remotive', 'Remote tech jobs worldwide'],
  ['arbeitnow', 'Arbeitnow', 'Europe and remote jobs'],
  ['jobicy', 'Jobicy', 'Remote jobs by category'],
]

export function FetchJobsModal({ onClose, onDone }) {
  const { toast } = useApp()
  const [source, setSource] = useState('remotive')
  const [query, setQuery] = useState('python')
  const [limit, setLimit] = useState(20)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const go = async (e) => {
    e.preventDefault(); setBusy(true); setError('')
    try {
      const out = await api.fetchJobs({ source, query, limit: Number(limit) })
      toast(`Found ${out.fetched} jobs, ${out.added} new`)
      onDone(); onClose()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <Modal title="Find new jobs" subtitle="From free public job boards. Nothing is scraped." onClose={onClose}>
      <form className="stack" style={{ gap: 16 }} onSubmit={go}>
        <div className="stack" style={{ gap: 8 }} role="radiogroup" aria-label="Job board">
          {SOURCES.map(([id, name, note]) => (
            <label key={id} className={`card row ${source === id ? 'hover' : ''}`} style={{ padding: 14, cursor: 'pointer', borderColor: source === id ? 'var(--accent)' : undefined }}>
              <input type="radio" name="source" value={id} checked={source === id} onChange={() => setSource(id)} />
              <Globe size={18} /><div><div style={{ fontWeight: 600 }}>{name}</div><div className="muted small">{note}</div></div>
            </label>
          ))}
        </div>
        <div className="grid-2" style={{ gap: 12 }}>
          <Field label="Keywords" id="kw"><input id="kw" className="input" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="python, react, java…" /></Field>
          <Field label="How many" id="lim"><input id="lim" className="input" type="number" min={1} max={50} value={limit} onChange={(e) => setLimit(e.target.value)} /></Field>
        </div>
        {error && <div className="alert error">{error}</div>}
        <button className="btn primary" disabled={busy}>{busy ? <Loader2 size={16} className="spin" /> : <Globe size={16} />}Fetch jobs</button>
      </form>
    </Modal>
  )
}

export function AddJobModal({ onClose, onDone }) {
  const { toast } = useApp()
  const [form, setForm] = useState({ title: '', company: '', location: '', url: '', salary: '', remote: false, description: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  const go = async (e) => {
    e.preventDefault(); setBusy(true); setError('')
    try {
      const job = await api.addJob({ ...form, url: form.url.trim() || null })
      toast('Job added')
      onDone(job); onClose()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <Modal wide title="Add a job" subtitle="Paste any job post, from LinkedIn, Naukri or anywhere." onClose={onClose}>
      <form className="stack" style={{ gap: 14 }} onSubmit={go}>
        <div className="grid-2" style={{ gap: 12 }}>
          <Field label="Job title *" id="t"><input id="t" className="input" required minLength={2} value={form.title} onChange={set('title')} /></Field>
          <Field label="Company" id="c"><input id="c" className="input" value={form.company} onChange={set('company')} /></Field>
          <Field label="Location" id="l"><input id="l" className="input" value={form.location} onChange={set('location')} /></Field>
          <Field label="Salary" id="s"><input id="s" className="input" value={form.salary} onChange={set('salary')} /></Field>
          <Field label="Link to the job post" id="u"><input id="u" className="input" type="url" value={form.url} onChange={set('url')} placeholder="https://…" /></Field>
          <label className="row" style={{ alignSelf: 'end', height: 44 }}><input type="checkbox" checked={form.remote} onChange={set('remote')} />Remote job</label>
        </div>
        <Field label="Job description *" id="d" hint="Paste the full description for a better match.">
          <textarea id="d" className="textarea" rows={10} required minLength={30} value={form.description} onChange={set('description')} />
        </Field>
        {error && <div className="alert error">{error}</div>}
        <button className="btn primary" disabled={busy}>{busy ? <Loader2 size={16} className="spin" /> : <Plus size={16} />}Add and score</button>
      </form>
    </Modal>
  )
}
