import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { KanbanSquare, Search } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'
import { STATUSES, scoreBand, timeAgo } from '../lib/format'
import { EmptyState, Skeleton } from '../components/Common'
import ApplicationDrawer from '../components/ApplicationDrawer'

export default function Tracker() {
  const { version, refresh, toast } = useApp()
  const [apps, setApps] = useState(null)
  const [q, setQ] = useState('')
  const [dragId, setDragId] = useState(null)
  const [overCol, setOverCol] = useState(null)
  const [open, setOpen] = useState(null)

  useEffect(() => { api.applications().then(setApps).catch((e) => { setApps([]); toast(e.message, 'error') }) }, [version, toast])

  const move = async (id, status) => {
    const app = apps.find((a) => a.id === id)
    if (!app || app.status === status) return
    setApps(apps.map((a) => (a.id === id ? { ...a, status } : a)))
    try { await api.updateApplication(id, { status }); refresh() } catch (e) { toast(e.message, 'error'); refresh() }
  }

  const needle = q.trim().toLowerCase()
  const visible = (apps || []).filter((a) => !needle || `${a.job.title} ${a.job.company}`.toLowerCase().includes(needle))

  return (
    <>
      <header className="page-head">
        <div><div className="sub">Drag cards between columns, or open one to edit</div><h1>Applications</h1></div>
        {apps?.length > 0 && (
          <div className="search" style={{ width: 280 }}>
            <Search size={16} /><input className="input" aria-label="Search applications" placeholder="Search…" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
        )}
      </header>

      {apps === null ? <Skeleton height={360} style={{ borderRadius: 18 }} /> : apps.length === 0 ? (
        <EmptyState icon={KanbanSquare} title="Nothing tracked yet" text="Save a job or draft an application from Job matches, and it shows up here."
          action={<Link className="btn primary" to="/matches">Go to job matches</Link>} />
      ) : (
        <div className="board">
          {STATUSES.map((s) => {
            const list = visible.filter((a) => a.status === s.id)
            return (
              <section key={s.id} className={`column ${overCol === s.id ? 'drop' : ''}`} aria-label={s.label}
                onDragOver={(e) => { e.preventDefault(); setOverCol(s.id) }} onDragLeave={() => setOverCol(null)}
                onDrop={(e) => { e.preventDefault(); setOverCol(null); move(Number(e.dataTransfer.getData('text/plain')), s.id) }}>
                <div className="column-head">
                  <span className="row" style={{ gap: 8 }}><span className="status-dot" style={{ background: `var(--st-${s.id})` }} />{s.label}</span>
                  <span className="muted small">{list.length}</span>
                </div>
                {list.map((a) => (
                  <div key={a.id} className={`kcard ${dragId === a.id ? 'dragging' : ''}`} draggable role="button" tabIndex={0}
                    onDragStart={(e) => { setDragId(a.id); e.dataTransfer.setData('text/plain', String(a.id)) }} onDragEnd={() => setDragId(null)}
                    onClick={() => setOpen(a)} onKeyDown={(e) => e.key === 'Enter' && setOpen(a)}>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>{a.job.title}</div>
                    <div className="muted small">{a.job.company || 'Unknown company'}</div>
                    <div className="row" style={{ justifyContent: 'space-between' }}>
                      {a.match_score != null ? <span className={`badge ${scoreBand(a.match_score).key}`}>{Math.round(a.match_score)}% match</span> : <span />}
                      <span className="muted small">{timeAgo(a.updated_at)}</span>
                    </div>
                    <select className="select" aria-label={`Move ${a.job.title}`} value={a.status} style={{ height: 34, padding: '4px 8px', fontSize: 12 }}
                      onClick={(e) => e.stopPropagation()} onChange={(e) => move(a.id, e.target.value)}>
                      {STATUSES.map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}
                    </select>
                  </div>
                ))}
                {list.length === 0 && <div className="muted small" style={{ textAlign: 'center', padding: '20px 0' }}>Drop here</div>}
              </section>
            )
          })}
        </div>
      )}

      {open && <ApplicationDrawer app={open} onClose={() => setOpen(null)} onChanged={refresh} />}
    </>
  )
}
