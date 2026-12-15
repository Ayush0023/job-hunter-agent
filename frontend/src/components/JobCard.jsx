import { Bookmark, BookmarkCheck, ExternalLink, MapPin, Sparkles, Wifi } from 'lucide-react'
import ScoreRing from './ScoreRing'
import { SkillChips } from './Common'
import { scoreBand, statusLabel, timeAgo } from '../lib/format'

export default function JobCard({ job, match, status, onOpen, onDraft, onSave }) {
  const band = scoreBand(match.score)
  return (
    <article className="card hover job-card">
      <ScoreRing score={match.score} />
      <div className="body">
        <div className="row" style={{ gap: 10 }}>
          <button className="job-title" onClick={onOpen}>{job.title}</button>
          <span className={`badge ${band.key}`}>{band.label}</span>
          {status && <span className="badge" style={{ background: 'var(--chip)', color: `var(--st-${status})` }}>{statusLabel(status)}</span>}
        </div>
        <div className="job-meta">
          <span>{job.company || 'Unknown company'}</span>
          {job.location && <><span>·</span><MapPin size={13} /><span>{job.location}</span></>}
          {job.remote && <><span>·</span><Wifi size={13} /><span>Remote</span></>}
          <span>·</span><span>{job.source === 'manual' ? 'Added by you' : job.source}</span>
          {job.posted_at && <><span>·</span><span>{timeAgo(job.posted_at)}</span></>}
        </div>
        <div style={{ marginTop: 10 }}>
          <SkillChips have={match.matched_skills} missing={match.missing_skills.slice(0, 3)} max={5} />
        </div>
      </div>
      <div className="row actions">
        {job.url && <a className="btn sm ghost icon-btn" href={job.url} target="_blank" rel="noreferrer" aria-label="Open original job post"><ExternalLink size={16} /></a>}
        {onSave && (
          <button className="btn sm" onClick={onSave} disabled={!!status} aria-label={status ? 'Already tracked' : 'Save to tracker'}>
            {status ? <BookmarkCheck size={16} /> : <Bookmark size={16} />}{status ? 'Tracked' : 'Save'}
          </button>
        )}
        <button className="btn sm soft" onClick={onDraft}><Sparkles size={16} />Draft application</button>
      </div>
    </article>
  )
}
