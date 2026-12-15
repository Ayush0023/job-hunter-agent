import { useEffect, useRef, useState } from 'react'
import { Check, FileText, GraduationCap, Loader2, Pencil, Plus, Trash2, Upload, X } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'
import { EmptyState, Field, Skeleton } from '../components/Common'
import { timeAgo } from '../lib/format'

export function Uploader({ onDone }) {
  const { toast } = useApp()
  const [mode, setMode] = useState('pdf')
  const [over, setOver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const input = useRef(null)

  const upload = async (file) => {
    if (!file) return
    setBusy(true); setError('')
    try { const r = await api.uploadResume(file); toast('Resume read'); onDone(r) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const paste = async () => {
    setBusy(true); setError('')
    try { const r = await api.pasteResume(text); toast('Resume read'); setText(''); onDone(r) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  return (
    <div className="card stack" style={{ gap: 14 }}>
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <h3>Add a resume</h3>
        <div className="segmented" role="radiogroup" aria-label="How to add">
          <button role="radio" aria-checked={mode === 'pdf'} className={mode === 'pdf' ? 'on' : ''} onClick={() => setMode('pdf')}>Upload PDF</button>
          <button role="radio" aria-checked={mode === 'text'} className={mode === 'text' ? 'on' : ''} onClick={() => setMode('text')}>Paste text</button>
        </div>
      </div>
      {mode === 'pdf' ? (
        <div className={`dropzone ${over ? 'over' : ''}`} role="button" tabIndex={0} aria-label="Upload resume PDF"
          onClick={() => input.current?.click()} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && input.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files[0]) }}>
          <input ref={input} type="file" accept=".pdf,.txt,application/pdf,text/plain" hidden onChange={(e) => upload(e.target.files[0])} />
          {busy ? <Loader2 size={28} className="spin" /> : <Upload size={28} />}
          <div style={{ fontWeight: 600, marginTop: 10 }}>{busy ? 'Reading your resume…' : 'Drop your resume PDF here'}</div>
          <div className="muted small">or click to choose a file · PDF or TXT, up to 5 MB</div>
        </div>
      ) : (
        <>
          <textarea className="textarea" rows={10} aria-label="Resume text" placeholder="Paste your full resume text here…" value={text} onChange={(e) => setText(e.target.value)} />
          <button className="btn primary" onClick={paste} disabled={busy || text.trim().length < 50}>{busy ? <Loader2 size={16} className="spin" /> : <Check size={16} />}Read resume</button>
        </>
      )}
      {error && <div className="alert error">{error}</div>}
    </div>
  )
}

function SkillEditor({ resume, onSaved }) {
  const { toast } = useApp()
  const [editing, setEditing] = useState(false)
  const [skills, setSkills] = useState(resume.skills)
  const [add, setAdd] = useState('')
  useEffect(() => setSkills(resume.skills), [resume])

  const save = async () => {
    try { const r = await api.updateResume(resume.id, { skills }); toast('Skills updated'); setEditing(false); onSaved(r) } catch (e) { toast(e.message, 'error') }
  }
  const push = () => { const s = add.trim(); if (s && !skills.includes(s)) setSkills([...skills, s]); setAdd('') }

  return (
    <div className="card stack" style={{ gap: 14 }}>
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <h3>Skills <span className="muted small">({resume.skills.length})</span></h3>
        {editing ? (
          <div className="row"><button className="btn sm ghost" onClick={() => { setSkills(resume.skills); setEditing(false) }}>Cancel</button><button className="btn sm primary" onClick={save}>Save skills</button></div>
        ) : <button className="btn sm" onClick={() => setEditing(true)}><Pencil size={14} />Edit</button>}
      </div>
      {editing ? (
        <>
          <div className="chips">
            {skills.map((s) => (
              <span key={s} className="chip">{s}<button aria-label={`Remove ${s}`} onClick={() => setSkills(skills.filter((x) => x !== s))}><X size={12} /></button></span>
            ))}
          </div>
          <div className="row">
            <input className="input" style={{ flex: 1 }} aria-label="Add a skill" placeholder="Add a skill, e.g. Docker" value={add}
              onChange={(e) => setAdd(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && push()} />
            <button className="btn icon-btn" onClick={push} aria-label="Add skill"><Plus size={16} /></button>
          </div>
        </>
      ) : Object.keys(resume.skill_groups || {}).length ? (
        <div className="stack" style={{ gap: 12 }}>
          {Object.entries(resume.skill_groups).map(([group, list]) => (
            <div key={group}>
              <div className="muted small" style={{ marginBottom: 6, textTransform: 'capitalize' }}>{group}</div>
              <div className="chips">{list.map((s) => <span key={s} className="chip">{s}</span>)}</div>
            </div>
          ))}
        </div>
      ) : <div className="muted">No skills found. Add them with Edit.</div>}
    </div>
  )
}

export default function Resume() {
  const { resumes, resumesLoaded, activeId, setActiveId, loadResumes, refresh, toast, confirm } = useApp()
  const [detail, setDetail] = useState(null)

  useEffect(() => {
    if (!activeId) { setDetail(null); return }
    api.resume(activeId).then(setDetail).catch((e) => toast(e.message, 'error'))
  }, [activeId, toast])

  const added = async (r) => { await loadResumes(); setActiveId(r.id); setDetail(r); refresh() }
  const remove = async (r) => {
    if (!(await confirm(`Delete "${r.name || r.filename}"? Its tracked applications are deleted too.`))) return
    try { await api.deleteResume(r.id); toast('Resume deleted'); await loadResumes(); refresh() } catch (e) { toast(e.message, 'error') }
  }

  return (
    <>
      <header className="page-head">
        <div><div className="sub">What the AI knows about you</div><h1>My resume</h1></div>
      </header>

      <section className="grid-2" style={{ gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1.4fr)', alignItems: 'start' }}>
        <div className="stack" style={{ gap: 16 }}>
          <Uploader onDone={added} />
          {resumes.length > 0 && (
            <div className="card stack" style={{ gap: 10 }}>
              <h3>Your resumes</h3>
              {resumes.map((r) => (
                <div key={r.id} className="row" style={{ padding: 10, borderRadius: 12, background: r.id === activeId ? 'var(--nav-active)' : 'transparent' }}>
                  <FileText size={18} />
                  <button className="job-title" style={{ fontSize: 14, flex: 1 }} onClick={() => setActiveId(r.id)}>
                    {r.name || r.filename}<div className="muted small" style={{ fontWeight: 400 }}>{r.filename} · {timeAgo(r.created_at)}</div>
                  </button>
                  {r.id === activeId && <span className="badge strong">Active</span>}
                  <button className="btn ghost icon-btn sm" aria-label={`Delete ${r.name || r.filename}`} onClick={() => remove(r)}><Trash2 size={15} /></button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="stack" style={{ gap: 16 }}>
          {!resumesLoaded ? <Skeleton height={300} style={{ borderRadius: 18 }} /> : !activeId ? (
            <EmptyState icon={FileText} title="No resume yet" text="Your resume stays on your own server. Only the AI provider you pick sees its text." />
          ) : !detail ? <Skeleton height={300} style={{ borderRadius: 18 }} /> : (
            <>
              <div className="card">
                <div className="muted small">Parsed by {detail.extracted_by.replace('+', ' + ')}</div>
                <h2 style={{ marginTop: 4 }}>{detail.name || 'Name not found'}</h2>
                {detail.headline && <div className="muted" style={{ marginTop: 4 }}>{detail.headline}</div>}
                <div className="row" style={{ marginTop: 12 }}>
                  <span className="chip">{detail.years_experience ? `${detail.years_experience} yrs experience` : 'Fresher'}</span>
                  <span className="chip">{detail.skills.length} skills</span>
                  <span className="chip">{detail.projects.length} projects</span>
                </div>
              </div>
              {detail.warnings?.map((w) => <div key={w} className="alert">{w}</div>)}
              <SkillEditor resume={detail} onSaved={(r) => { setDetail(r); loadResumes(); refresh() }} />
              {detail.experience.length > 0 && (
                <div className="card stack" style={{ gap: 12 }}>
                  <h3>Experience</h3>
                  {detail.experience.map((x, i) => (
                    <div key={i}><strong>{x.title || x.role}</strong>{x.company && <span className="muted"> · {x.company}</span>}
                      {(x.duration || x.dates) && <div className="muted small">{x.duration || x.dates}</div>}
                      {[].concat(x.highlights || x.summary || []).map((h, j) => <div key={j} className="small" style={{ marginTop: 4 }}>• {h}</div>)}</div>
                  ))}
                </div>
              )}
              {detail.projects.length > 0 && (
                <div className="card stack" style={{ gap: 12 }}>
                  <h3>Projects</h3>
                  {detail.projects.map((p, i) => (
                    <div key={i}><strong>{p.name}</strong>{p.tech?.length > 0 && <span className="muted small"> · {[].concat(p.tech).join(', ')}</span>}
                      {p.summary && <div className="small muted" style={{ marginTop: 4 }}>{p.summary}</div>}</div>
                  ))}
                </div>
              )}
              {detail.education.length > 0 && (
                <div className="card stack" style={{ gap: 8 }}>
                  <h3 className="row"><GraduationCap size={18} />Education</h3>
                  {detail.education.map((e, i) => <div key={i} className="small">{e}</div>)}
                </div>
              )}
            </>
          )}
        </div>
      </section>
    </>
  )
}
