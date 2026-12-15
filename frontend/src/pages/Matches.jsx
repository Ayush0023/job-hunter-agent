import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { FileText, Globe, Plus, Search, Target } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'
import { EmptyState, SkeletonCards } from '../components/Common'
import JobCard from '../components/JobCard'
import AgentDrawer from '../components/AgentDrawer'
import JobDetailModal from '../components/JobDetailModal'
import { AddJobModal, FetchJobsModal } from '../components/JobModals'

const BANDS = [['all', 'All', 0], ['fair', 'Fair+', 45], ['strong', 'Strong', 70]]
const SORTS = [['score', 'Best match'], ['new', 'Newest']]

export default function Matches() {
  const { activeResume, resumesLoaded, version, refresh, toast } = useApp()
  const [items, setItems] = useState(null)
  const [q, setQ] = useState('')
  const [band, setBand] = useState('all')
  const [remoteOnly, setRemoteOnly] = useState(false)
  const [sort, setSort] = useState('score')
  const [modal, setModal] = useState(null)
  const [draftJob, setDraftJob] = useState(null)
  const [openMatch, setOpenMatch] = useState(null)

  useEffect(() => {
    if (!activeResume) { setItems([]); return }
    setItems(null)
    api.matches(activeResume.id, 200).then(setItems).catch((e) => { setItems([]); toast(e.message, 'error') })
  }, [activeResume, version, toast])

  const shown = useMemo(() => {
    if (!items) return []
    const min = BANDS.find((b) => b[0] === band)[2]
    const needle = q.trim().toLowerCase()
    const list = items.filter((m) => m.match.score >= min && (!remoteOnly || m.job.remote) &&
      (!needle || `${m.job.title} ${m.job.company} ${m.job.location} ${m.job.skills.join(' ')}`.toLowerCase().includes(needle)))
    if (sort === 'new') list.sort((a, b) => new Date(b.job.posted_at || b.job.created_at) - new Date(a.job.posted_at || a.job.created_at))
    return list
  }, [items, q, band, remoteOnly, sort])

  const save = async (m) => {
    try { await api.track({ resume_id: activeResume.id, job_id: m.job.id }); toast('Saved to your tracker'); refresh() } catch (e) { toast(e.message, 'error') }
  }

  return (
    <>
      <header className="page-head">
        <div>
          <div className="sub">{activeResume ? `Ranked for ${activeResume.name || activeResume.filename}` : 'Job matches'}</div>
          <h1>Job matches</h1>
        </div>
        <div className="row">
          <button className="btn" onClick={() => setModal('add')}><Plus size={16} />Add job</button>
          <button className="btn primary" onClick={() => setModal('fetch')}><Globe size={16} />Find new jobs</button>
        </div>
      </header>

      {activeResume && (
        <div className="row" style={{ marginBottom: 18, gap: 12 }}>
          <div className="search" style={{ flex: '1 1 260px' }}>
            <Search size={16} />
            <input className="input" aria-label="Search jobs" placeholder="Search title, company, skill…" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div className="segmented" role="radiogroup" aria-label="Minimum match">
            {BANDS.map(([id, label]) => <button key={id} role="radio" aria-checked={band === id} className={band === id ? 'on' : ''} onClick={() => setBand(id)}>{label}</button>)}
          </div>
          <div className="segmented" role="radiogroup" aria-label="Sort">
            {SORTS.map(([id, label]) => <button key={id} role="radio" aria-checked={sort === id} className={sort === id ? 'on' : ''} onClick={() => setSort(id)}>{label}</button>)}
          </div>
          <label className="row small"><input type="checkbox" checked={remoteOnly} onChange={(e) => setRemoteOnly(e.target.checked)} />Remote only</label>
        </div>
      )}

      <div className="stack">
        {!resumesLoaded || items === null ? <SkeletonCards count={5} /> : !activeResume ? (
          <EmptyState icon={FileText} title="Add your resume first" text="Matches are ranked against your resume." action={<Link className="btn primary" to="/resume">Add resume</Link>} />
        ) : items.length === 0 ? (
          <EmptyState icon={Target} title="No jobs yet" text="Fetch remote jobs from free boards, or paste a job you found on LinkedIn, Naukri or anywhere."
            action={<div className="row"><button className="btn" onClick={() => setModal('add')}><Plus size={16} />Add job</button><button className="btn primary" onClick={() => setModal('fetch')}><Globe size={16} />Find new jobs</button></div>} />
        ) : shown.length === 0 ? (
          <EmptyState icon={Search} title="Nothing matches these filters" text="Try another search or lower the minimum match." />
        ) : (
          <>
            <div className="muted small">{shown.length} of {items.length} jobs</div>
            {shown.map((m) => (
              <JobCard key={m.job.id} job={m.job} match={m.match} status={m.application_status}
                onOpen={() => setOpenMatch(m)} onDraft={() => setDraftJob(m.job)} onSave={() => save(m)} />
            ))}
          </>
        )}
      </div>

      {modal === 'fetch' && <FetchJobsModal onClose={() => setModal(null)} onDone={refresh} />}
      {modal === 'add' && <AddJobModal onClose={() => setModal(null)} onDone={refresh} />}
      {draftJob && <AgentDrawer job={draftJob} onClose={() => setDraftJob(null)} />}
      {openMatch && <JobDetailModal jobId={openMatch.job.id} match={openMatch.match} onClose={() => setOpenMatch(null)} onDraft={setDraftJob} onDeleted={refresh} />}
    </>
  )
}
