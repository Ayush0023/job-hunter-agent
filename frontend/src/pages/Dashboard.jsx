import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Briefcase, FileText, Send, Target, TrendingUp, Upload } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'
import { STATUSES, greeting } from '../lib/format'
import { EmptyState, Skeleton, SkeletonCards } from '../components/Common'
import ActivityChart from '../components/ActivityChart'
import JobCard from '../components/JobCard'
import AgentDrawer from '../components/AgentDrawer'
import JobDetailModal from '../components/JobDetailModal'

function Stat({ icon: Icon, label, value, note }) {
  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <span className="stat-label">{label}</span><Icon size={18} className="muted" />
      </div>
      <div className="stat-value">{value}</div>
      {note && <div className="stat-note">{note}</div>}
    </div>
  )
}

export default function Dashboard() {
  const { activeResume, resumesLoaded, version, toast, refresh } = useApp()
  const [stats, setStats] = useState(null)
  const [matches, setMatches] = useState(null)
  const [draftJob, setDraftJob] = useState(null)
  const [openMatch, setOpenMatch] = useState(null)
  const navigate = useNavigate()

  useEffect(() => { api.stats().then(setStats).catch((e) => toast(e.message, 'error')) }, [version, toast])
  useEffect(() => {
    if (!activeResume) { setMatches([]); return }
    api.matches(activeResume.id, 5).then(setMatches).catch((e) => { setMatches([]); toast(e.message, 'error') })
  }, [activeResume, version, toast])

  const first = activeResume?.name?.split(' ')[0]
  const sent = stats ? stats.total_applications - stats.by_status.saved : 0

  const save = async (m) => {
    try { await api.track({ resume_id: activeResume.id, job_id: m.job.id }); toast('Saved to your tracker'); refresh() } catch (e) { toast(e.message, 'error') }
  }

  return (
    <>
      <header className="page-head">
        <div>
          <div className="sub">{greeting()}{first ? `, ${first}` : ''}</div>
          <h1>Your job hunt at a glance</h1>
        </div>
        <div className="row">
          <button className="btn" onClick={() => navigate('/resume')}><Upload size={16} />Resume</button>
          <button className="btn primary" onClick={() => navigate('/matches')}><Target size={16} />See matches</button>
        </div>
      </header>

      <section className="grid-4">
        {stats ? (
          <>
            <Stat icon={Briefcase} label="Jobs in your list" value={stats.total_jobs} note={`${stats.total_resumes} resume${stats.total_resumes === 1 ? '' : 's'} added`} />
            <Stat icon={Target} label="Average match" value={stats.average_match != null ? `${Math.round(stats.average_match)}%` : '–'} note="Across tracked jobs" />
            <Stat icon={Send} label="Applications sent" value={sent} note={`${stats.by_status.saved} saved for later`} />
            <Stat icon={TrendingUp} label="Response rate" value={stats.response_rate != null ? `${Math.round(stats.response_rate * 100)}%` : '–'} note={`${stats.by_status.interview} interview${stats.by_status.interview === 1 ? '' : 's'}, ${stats.by_status.offer} offer${stats.by_status.offer === 1 ? '' : 's'}`} />
          </>
        ) : Array.from({ length: 4 }, (_, i) => <Skeleton key={i} height={128} style={{ borderRadius: 18 }} />)}
      </section>

      <section className="grid-2" style={{ marginTop: 20, gridTemplateColumns: 'minmax(0, 1.7fr) minmax(0, 1fr)' }}>
        <div className="stack">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h2>Top matches</h2>
            <Link to="/matches" className="row small">View all <ArrowRight size={14} /></Link>
          </div>
          {!resumesLoaded || matches === null ? <SkeletonCards /> : !activeResume ? (
            <EmptyState icon={FileText} title="Add your resume to start" text="Upload a PDF or paste your resume. The AI reads your skills and ranks jobs for you."
              action={<Link className="btn primary" to="/resume"><Upload size={16} />Add resume</Link>} />
          ) : matches.length === 0 ? (
            <EmptyState icon={Briefcase} title="No jobs yet" text="Fetch jobs from free job boards or paste one you found."
              action={<Link className="btn primary" to="/matches">Find jobs</Link>} />
          ) : matches.map((m) => (
            <JobCard key={m.job.id} job={m.job} match={m.match} status={m.application_status}
              onOpen={() => setOpenMatch(m)} onDraft={() => setDraftJob(m.job)} onSave={() => save(m)} />
          ))}
        </div>

        <div className="stack">
          <div className="card">
            <h3 style={{ marginBottom: 4 }}>Applications, last 14 days</h3>
            <div className="muted small" style={{ marginBottom: 14 }}>Counted on the day you mark a job applied</div>
            {stats ? <ActivityChart days={stats.recent_activity} /> : <Skeleton height={120} />}
          </div>
          <div className="card">
            <h3 style={{ marginBottom: 14 }}>Pipeline</h3>
            <div className="stack" style={{ gap: 12 }}>
              {STATUSES.map((s) => {
                const n = stats?.by_status[s.id] ?? 0
                const total = Math.max(1, stats?.total_applications ?? 0)
                return (
                  <div key={s.id}>
                    <div className="row" style={{ justifyContent: 'space-between', fontSize: 13 }}>
                      <span className="row" style={{ gap: 8 }}><span className="status-dot" style={{ background: `var(--st-${s.id})` }} />{s.label}</span><strong>{n}</strong>
                    </div>
                    <div className="bar" style={{ marginTop: 6 }}><div style={{ width: `${(n / total) * 100}%`, background: `var(--st-${s.id})` }} /></div>
                  </div>
                )
              })}
            </div>
            <Link to="/tracker" className="btn" style={{ marginTop: 16, width: '100%' }}>Open tracker</Link>
          </div>
        </div>
      </section>

      {draftJob && <AgentDrawer job={draftJob} onClose={() => setDraftJob(null)} />}
      {openMatch && <JobDetailModal jobId={openMatch.job.id} match={openMatch.match} onClose={() => setOpenMatch(null)} onDraft={setDraftJob} onDeleted={refresh} />}
    </>
  )
}
