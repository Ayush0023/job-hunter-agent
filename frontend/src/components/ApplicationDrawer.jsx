import { useState } from 'react'
import { Check, Download, ExternalLink, Loader2, Trash2 } from 'lucide-react'
import { Drawer } from './Overlay'
import { Field, SkillChips } from './Common'
import ScoreRing from './ScoreRing'
import CopyButton from './CopyButton'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'
import { STATUSES, downloadText, timeAgo } from '../lib/format'

export default function ApplicationDrawer({ app, onClose, onChanged }) {
  const { toast, confirm } = useApp()
  const [status, setStatus] = useState(app.status)
  const [notes, setNotes] = useState(app.notes)
  const [cover, setCover] = useState(app.cover_note)
  const [answers, setAnswers] = useState(app.answers)
  const [busy, setBusy] = useState(false)
  const job = app.job

  const save = async () => {
    setBusy(true)
    try {
      await api.updateApplication(app.id, { status, notes, cover_note: cover, answers })
      toast('Saved'); onChanged(); onClose()
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }
  const remove = async () => {
    if (!(await confirm('Remove this application from your tracker? The job stays in your list.', 'Remove'))) return
    try { await api.deleteApplication(app.id); toast('Removed from tracker'); onChanged(); onClose() } catch (e) { toast(e.message, 'error') }
  }
  const text = `${cover}\n\n${answers.map((a) => `Q: ${a.question}\nA: ${a.answer}`).join('\n\n')}`.trim()

  return (
    <Drawer title={job.title} subtitle={[job.company, job.location].filter(Boolean).join(' · ')} onClose={onClose}>
      <div className="card row" style={{ gap: 16 }}>
        {app.match_score != null && <ScoreRing score={app.match_score} size={60} />}
        <div className="stack" style={{ gap: 4, flex: 1 }}>
          <span className="muted small">Added {timeAgo(app.created_at)}{app.applied_at ? ` · applied ${timeAgo(app.applied_at)}` : ''}</span>
          {job.url && <a href={job.url} target="_blank" rel="noreferrer" className="row small"><ExternalLink size={14} />Open job post</a>}
        </div>
      </div>

      <Field label="Status">
        <div className="segmented" role="radiogroup" aria-label="Status" style={{ flexWrap: 'wrap' }}>
          {STATUSES.map((s) => (
            <button key={s.id} role="radio" aria-checked={status === s.id} className={status === s.id ? 'on' : ''} onClick={() => setStatus(s.id)}>
              <span className="status-dot" style={{ background: `var(--st-${s.id})` }} />{s.label}
            </button>
          ))}
        </div>
      </Field>

      <SkillChips have={app.matched_skills} missing={app.missing_skills} max={10} />

      <Field label="Your notes" id="notes" hint="Recruiter name, follow-up date, anything.">
        <textarea id="notes" className="textarea" rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} />
      </Field>

      {cover || answers.length ? (
        <>
          <Field label="Cover note" id="dcover">
            <textarea id="dcover" className="textarea" rows={10} value={cover} onChange={(e) => setCover(e.target.value)} />
            <div className="row"><CopyButton text={cover} label="Copy note" /></div>
          </Field>
          {answers.map((a, i) => (
            <Field key={i} label={a.question} id={`da-${i}`}>
              <textarea id={`da-${i}`} className="textarea" rows={3} value={a.answer}
                onChange={(e) => setAnswers(answers.map((x, j) => (j === i ? { ...x, answer: e.target.value } : x)))} />
            </Field>
          ))}
        </>
      ) : <div className="muted small">No draft yet. Use "Draft application" on the Job matches page.</div>}

      <div className="row" style={{ position: 'sticky', bottom: -24, background: 'var(--card)', padding: '12px 0', borderTop: '1px solid var(--border)' }}>
        <button className="btn primary" onClick={save} disabled={busy}>{busy ? <Loader2 size={16} className="spin" /> : <Check size={16} />}Save</button>
        {text && <button className="btn" onClick={() => downloadText(`${job.company || 'job'}-application.txt`.replace(/\s+/g, '-'), text)}><Download size={16} />Download</button>}
        <span className="spacer" />
        <button className="btn danger ghost" onClick={remove}><Trash2 size={16} />Remove</button>
      </div>
    </Drawer>
  )
}
