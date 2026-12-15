import { useState } from 'react'
import { Briefcase, Loader2, Sparkles } from 'lucide-react'
import { api } from '../lib/api'
import { useApp } from '../lib/AppContext'
import { Uploader } from './Resume'

// First screen for a new visitor: add your own resume, or try the app with a sample one.
export default function Welcome() {
  const { loadResumes, setActiveId, refresh, toast } = useApp()
  const [busy, setBusy] = useState(false)

  const done = async (r) => { setActiveId(r.id); await loadResumes(); refresh() }
  const trySample = async () => {
    setBusy(true)
    try { const r = await api.sampleResume(); toast('Sample resume loaded'); await done(r) } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }

  return (
    <main className="welcome" id="main">
      <div className="welcome-inner stack" style={{ gap: 18 }}>
        <div className="brand" style={{ padding: 0 }}><span className="brand-mark"><Briefcase size={18} /></span>Job Hunter</div>
        <div>
          <h1>Start with your resume</h1>
          <p className="muted" style={{ marginTop: 6 }}>Upload your resume PDF or paste its text. The AI reads your skills, ranks jobs for you and drafts applications. Your resume is only visible in this browser.</p>
        </div>
        <Uploader onDone={done} />
        <div className="row" style={{ justifyContent: 'center', gap: 8 }}>
          <span className="muted small">No resume handy?</span>
          <button className="btn ghost" onClick={trySample} disabled={busy}>
            {busy ? <Loader2 size={16} className="spin" /> : <Sparkles size={16} />}Try with a sample resume
          </button>
        </div>
      </div>
    </main>
  )
}
