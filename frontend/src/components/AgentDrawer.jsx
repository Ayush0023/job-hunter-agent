import { useEffect, useState } from 'react'
import { Bot, Check, Download, Loader2, Plus, Sparkles, Trash2 } from 'lucide-react'
import { Drawer } from './Overlay'
import { Field, MatchBreakdown, SkillChips } from './Common'
import ScoreRing from './ScoreRing'
import CopyButton from './CopyButton'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'
import { downloadText } from '../lib/format'

const STEPS = [
  ['analyze_job', 'Reading the job description'],
  ['score_match', 'Scoring your match'],
  ['draft_cover_note', 'Writing a tailored cover note'],
  ['draft_answers', 'Answering form questions'],
  ['review', 'Checking every claim against your resume'],
]
const TONES = [['professional', 'Professional'], ['enthusiastic', 'Enthusiastic'], ['concise', 'Concise']]

export default function AgentDrawer({ job, onClose }) {
  const { activeResume, toast, refresh } = useApp()
  const [tone, setTone] = useState('professional')
  const [questions, setQuestions] = useState([])
  const [draftQ, setDraftQ] = useState('')
  const [running, setRunning] = useState(false)
  const [tick, setTick] = useState(0)
  const [result, setResult] = useState(null)
  const [cover, setCover] = useState('')
  const [answers, setAnswers] = useState([])
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!running) return
    const t = setInterval(() => setTick((n) => Math.min(n + 1, STEPS.length - 1)), 900)
    return () => clearInterval(t)
  }, [running])

  const run = async () => {
    setRunning(true); setTick(0); setError('')
    try {
      const out = await api.runAgent({ resume_id: activeResume.id, job_id: job.id, tone, questions })
      setResult(out)
      setCover(out.application.cover_note)
      setAnswers(out.application.answers)
      refresh()
    } catch (e) {
      setError(e.message)
    } finally {
      setRunning(false)
    }
  }

  const save = async () => {
    setSaving(true)
    try {
      await api.updateApplication(result.application.id, { cover_note: cover, answers })
      toast('Draft saved to your tracker')
      refresh()
    } catch (e) { toast(e.message, 'error') } finally { setSaving(false) }
  }

  const fullText = () => `${cover}\n\n${answers.map((a) => `Q: ${a.question}\nA: ${a.answer}`).join('\n\n')}`
  const addQuestion = () => {
    const q = draftQ.trim()
    if (q && questions.length < 10) { setQuestions([...questions, q]); setDraftQ('') }
  }
  const doneSteps = result ? new Set(result.steps.map((s) => s.split(' ')[0])) : null

  return (
    <Drawer title="Draft application" subtitle={`${job.title}${job.company ? ` at ${job.company}` : ''}`} onClose={onClose}>
      {!activeResume && <div className="alert">Add your resume first, on the My resume page.</div>}

      {!result && !running && (
        <div className="stack" style={{ gap: 16 }}>
          <Field label="Tone">
            <div className="segmented" role="radiogroup" aria-label="Tone">
              {TONES.map(([id, label]) => (
                <button key={id} role="radio" aria-checked={tone === id} className={tone === id ? 'on' : ''} onClick={() => setTone(id)}>{label}</button>
              ))}
            </div>
          </Field>
          <Field label="Extra form questions (optional)" id="q" hint="The agent always answers 4 common questions. Add any the job form asks.">
            <div className="row">
              <input id="q" className="input" value={draftQ} placeholder="e.g. Why do you want to work remotely?"
                onChange={(e) => setDraftQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && addQuestion()} />
              <button className="btn icon-btn" onClick={addQuestion} aria-label="Add question"><Plus size={18} /></button>
            </div>
            {questions.length > 0 && (
              <div className="stack" style={{ gap: 6, marginTop: 6 }}>
                {questions.map((q, i) => (
                  <div key={i} className="row small" style={{ justifyContent: 'space-between' }}>
                    <span>{q}</span>
                    <button className="btn ghost icon-btn sm" aria-label="Remove question" onClick={() => setQuestions(questions.filter((_, j) => j !== i))}><Trash2 size={14} /></button>
                  </div>
                ))}
              </div>
            )}
          </Field>
          {error && <div className="alert error">{error}</div>}
          <button className="btn primary" onClick={run} disabled={!activeResume}><Sparkles size={18} />Run AI agent</button>
        </div>
      )}

      {(running || result) && (
        <div className="card" style={{ padding: 16 }}>
          <div className="row" style={{ marginBottom: 12, gap: 8 }}><Bot size={18} /><strong>Agent steps</strong>
            {result && <span className="muted small" style={{ marginLeft: 'auto' }}>{result.llm_used ? 'Written with AI' : 'Written from templates (AI is off)'}</span>}
          </div>
          <div className="steps">
            {STEPS.map(([id, label], i) => {
              const done = doneSteps ? doneSteps.has(id) : i < tick
              const active = running && i === tick
              return (
                <div key={id} className={`step ${done ? 'done' : ''} ${active ? 'active' : ''}`}>
                  <span className="dot">{done ? <Check size={13} /> : active ? <Loader2 size={13} className="spin" /> : i + 1}</span>{label}
                </div>
              )
            })}
            {result?.steps.includes('revise') && <div className="step done"><span className="dot"><Check size={13} /></span>Fixed claims that weren't in your resume</div>}
          </div>
        </div>
      )}

      {result && (
        <>
          <div className="card row" style={{ gap: 18, alignItems: 'flex-start' }}>
            <ScoreRing score={result.match.score} size={72} />
            <div style={{ flex: 1 }}><MatchBreakdown match={result.match} /></div>
          </div>
          <SkillChips have={result.match.matched_skills} missing={result.match.missing_skills} max={12} />
          {result.warnings.map((w) => <div key={w} className="alert">{w}</div>)}
          {result.application.review_notes.length > 0 && (
            <div className="alert">{result.application.review_notes.join(' ')}</div>
          )}

          <Field label="Cover note" id="cover">
            <textarea id="cover" className="textarea" rows={12} value={cover} onChange={(e) => setCover(e.target.value)} />
            <div className="row"><CopyButton text={cover} label="Copy note" /></div>
          </Field>

          <div className="stack" style={{ gap: 14 }}>
            <strong>Form answers</strong>
            {answers.map((a, i) => (
              <Field key={i} label={a.question} id={`ans-${i}`}>
                <textarea id={`ans-${i}`} className="textarea" rows={4} value={a.answer}
                  onChange={(e) => setAnswers(answers.map((x, j) => (j === i ? { ...x, answer: e.target.value } : x)))} />
                <div className="row"><CopyButton text={a.answer} /></div>
              </Field>
            ))}
          </div>

          <div className="row" style={{ position: 'sticky', bottom: -24, background: 'var(--card)', padding: '12px 0', borderTop: '1px solid var(--border)' }}>
            <button className="btn primary" onClick={save} disabled={saving}>{saving ? <Loader2 size={16} className="spin" /> : <Check size={16} />}Save edits</button>
            <button className="btn" onClick={() => downloadText(`${job.company || 'job'}-application.txt`.replace(/\s+/g, '-'), fullText())}><Download size={16} />Download .txt</button>
            <button className="btn ghost" onClick={() => { setResult(null) }}>Run again</button>
          </div>
        </>
      )}
    </Drawer>
  )
}
