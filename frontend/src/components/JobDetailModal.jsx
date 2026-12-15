import { useEffect, useState } from 'react'
import { ExternalLink, Sparkles, Trash2 } from 'lucide-react'
import { Modal } from './Overlay'
import { MatchBreakdown, Skeleton, SkillChips } from './Common'
import ScoreRing from './ScoreRing'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'

export default function JobDetailModal({ jobId, match, onClose, onDraft, onDeleted }) {
  const { toast, confirm } = useApp()
  const [job, setJob] = useState(null)
  useEffect(() => { api.job(jobId).then(setJob).catch((e) => toast(e.message, 'error')) }, [jobId, toast])

  const remove = async () => {
    if (!(await confirm('Remove this job from your list? Its tracked application is removed too.', 'Remove'))) return
    try { await api.deleteJob(jobId); toast('Job removed'); onDeleted?.(); onClose() } catch (e) { toast(e.message, 'error') }
  }

  return (
    <Modal wide title={job?.title || 'Loading…'} subtitle={job ? [job.company, job.location, job.salary].filter(Boolean).join(' · ') : ''} onClose={onClose}>
      {!job ? <><Skeleton height={80} /><Skeleton height={200} /></> : (
        <>
          {match && (
            <div className="card row" style={{ gap: 20, alignItems: 'flex-start' }}>
              <ScoreRing score={match.score} size={80} />
              <div style={{ flex: 1 }}><MatchBreakdown match={match} /></div>
            </div>
          )}
          <div className="stack" style={{ gap: 8 }}>
            <strong>Skills in this job</strong>
            <SkillChips have={match ? match.matched_skills : job.skills} missing={match?.missing_skills || []} preferred={match?.missing_preferred || []} max={30} />
          </div>
          <div className="stack" style={{ gap: 8 }}>
            <strong>Description</strong>
            <div className="pre muted" style={{ maxHeight: 340, overflow: 'auto', fontSize: 14, lineHeight: 1.6 }}>{job.description}</div>
          </div>
          <div className="row">
            <button className="btn primary" onClick={() => { onClose(); onDraft(job) }}><Sparkles size={16} />Draft application</button>
            {job.url && <a className="btn" href={job.url} target="_blank" rel="noreferrer"><ExternalLink size={16} />Open job post</a>}
            <span className="spacer" />
            <button className="btn danger ghost" onClick={remove}><Trash2 size={16} />Remove job</button>
          </div>
        </>
      )}
    </Modal>
  )
}
