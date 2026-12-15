// Demo mode: an in-memory copy of the real API, built from real backend responses
// (backend/scripts/build_demo_data.py). Used only when VITE_DEMO=1, for a click-through preview.
import data from './demo-data.json'

const clone = (x) => JSON.parse(JSON.stringify(x))
const state = {
  resumes: clone(data.resumes),
  resume: clone(data.resume),
  matches: clone(data.matches),
  jobs: clone(data.jobs),
  apps: clone(data.applications),
}
const NOT_IN_DEMO = 'This is a demo with sample data. Run the app on your laptop to upload, fetch or add real jobs.'

function fail(message, status = 400) {
  const err = new Error(message)
  err.status = status
  throw err
}

function stats() {
  const by = { saved: 0, applied: 0, interview: 0, offer: 0, rejected: 0 }
  state.apps.forEach((a) => { by[a.status] += 1 })
  const sent = by.applied + by.interview + by.offer + by.rejected
  const scores = state.apps.map((a) => a.match_score).filter((s) => s != null)
  const days = Array.from({ length: 14 }, (_, i) => {
    const d = new Date(Date.now() - (13 - i) * 86400e3).toISOString().slice(0, 10)
    return { date: d, applied: state.apps.filter((a) => a.applied_at && a.applied_at.slice(0, 10) === d).length }
  })
  return {
    total_jobs: Object.keys(state.jobs).length, total_resumes: state.resumes.length, total_applications: state.apps.length,
    by_status: by, average_match: scores.length ? Math.round((scores.reduce((x, y) => x + y, 0) / scores.length) * 10) / 10 : null,
    response_rate: sent ? Math.round(((by.interview + by.offer + by.rejected) / sent) * 1000) / 1000 : null, recent_activity: days,
  }
}

function withStatus() {
  return state.matches.map((m) => ({ ...m, application_status: state.apps.find((a) => a.job_id === m.job.id)?.status ?? null }))
}

function upsertApp(jobId, extra = {}) {
  let app = state.apps.find((a) => a.job_id === jobId)
  const now = new Date().toISOString()
  if (!app) {
    const m = state.matches.find((x) => x.job.id === jobId)
    app = { id: Math.max(0, ...state.apps.map((a) => a.id)) + 1, job_id: jobId, resume_id: state.resume.id, status: 'saved',
      match_score: m.match.score, matched_skills: m.match.matched_skills, missing_skills: m.match.missing_skills, cover_note: '',
      answers: [], review_notes: [], notes: '', applied_at: null, created_at: now, updated_at: now, job: m.job }
    state.apps.unshift(app)
  }
  Object.assign(app, extra, { updated_at: now })
  return app
}

export async function demoRequest(path, { method = 'GET', body } = {}) {
  await new Promise((r) => setTimeout(r, 180))
  const [p] = path.split('?')
  const id = Number(p.split('/').pop())
  const route = `${method} ${p.replace(/\/\d+(?=\/|$)/g, '/:id')}`
  switch (route) {
    case 'GET /api/health': return { status: 'ok' }
    case 'GET /api/llm/status': return { provider: 'offline', model: '', available: false, embedding: 'local-hash-768', error: null }
    case 'POST /api/llm/test': return { ok: false, error: { code: 'demo', message: 'Demo mode has no AI connected.', hint: 'On your laptop, set LLM_PROVIDER=gemini and GEMINI_API_KEY in backend/.env, then restart.' } }
    case 'GET /api/stats': return stats()
    case 'GET /api/resumes': return clone(state.resumes)
    case 'GET /api/resumes/:id': return clone(state.resume)
    case 'PATCH /api/resumes/:id': {
      if (body.skills) state.resume.skills = body.skills
      state.resume.skill_groups = { skills: state.resume.skills }
      state.resumes[0].skills = state.resume.skills
      return clone(state.resume)
    }
    case 'GET /api/resumes/:id/matches': return clone(withStatus())
    case 'GET /api/jobs/:id': return clone(state.jobs[id])
    case 'POST /api/applications': return clone(upsertApp(body.job_id))
    case 'GET /api/applications': return clone(state.apps)
    case 'PATCH /api/applications/:id': {
      const app = state.apps.find((a) => a.id === id) || fail('Application not found.', 404)
      if (body.status && body.status !== 'saved' && !app.applied_at) app.applied_at = new Date().toISOString()
      Object.assign(app, body, { updated_at: new Date().toISOString() })
      return clone(app)
    }
    case 'DELETE /api/applications/:id': state.apps = state.apps.filter((a) => a.id !== id); return null
    case 'POST /api/agent/run': {
      const run = clone(data.runs[body.job_id])
      const app = upsertApp(body.job_id, { cover_note: run.application.cover_note, answers: run.application.answers, review_notes: run.application.review_notes })
      return { ...run, application: clone(app) }
    }
    default: return fail(NOT_IN_DEMO)
  }
}
