// Small API client. In development Vite proxies /api to the backend.
const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

function messageFrom(body, status) {
  if (!body) return `Request failed (${status})`
  if (typeof body.detail === 'string') return body.detail
  if (Array.isArray(body.detail)) return body.detail.map((d) => `${(d.loc || []).slice(-1)[0]}: ${d.msg}`).join('; ')
  return `Request failed (${status})`
}

const DEMO = import.meta.env.VITE_DEMO === '1'

// No login: each browser gets a random id, so every visitor only sees their own resume and results.
export function visitorId() {
  let id = localStorage.getItem('jha-visitor')
  if (!id || !/^[A-Za-z0-9_-]{8,64}$/.test(id)) {
    id = (globalThis.crypto?.randomUUID?.() || `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`)
    localStorage.setItem('jha-visitor', id)
  }
  return id
}

export async function request(path, { method = 'GET', body, form } = {}) {
  if (DEMO) {
    const { demoRequest } = await import('../demo/demoServer.js')
    try { return await demoRequest(path, { method, body }) } catch (e) { throw new ApiError(e.message, e.status || 400) }
  }
  let res
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers: { 'X-Visitor-Id': visitorId(), ...(!form && body ? { 'Content-Type': 'application/json' } : {}) },
      body: form || (body ? JSON.stringify(body) : undefined),
    })
  } catch {
    throw new ApiError('Cannot reach the server. Is the backend running on port 8000?', 0)
  }
  if (res.status === 204) return null
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(messageFrom(data, res.status), res.status)
  return data
}

export const api = {
  health: () => request('/api/health'),
  llmStatus: () => request('/api/llm/status'),
  llmTest: () => request('/api/llm/test', { method: 'POST' }),
  stats: () => request('/api/stats'),

  resumes: () => request('/api/resumes'),
  resume: (id) => request(`/api/resumes/${id}`),
  uploadResume: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('/api/resumes', { method: 'POST', form })
  },
  sampleResume: () => request('/api/resumes/sample', { method: 'POST' }),
  pasteResume: (text) => request('/api/resumes/text', { method: 'POST', body: { text } }),
  updateResume: (id, body) => request(`/api/resumes/${id}`, { method: 'PATCH', body }),
  deleteResume: (id) => request(`/api/resumes/${id}`, { method: 'DELETE' }),
  matches: (id, limit = 50) => request(`/api/resumes/${id}/matches?limit=${limit}`),

  jobs: (params = {}) => request(`/api/jobs?${new URLSearchParams(params)}`),
  job: (id) => request(`/api/jobs/${id}`),
  addJob: (body) => request('/api/jobs', { method: 'POST', body }),
  fetchJobs: (body) => request('/api/jobs/fetch', { method: 'POST', body }),
  deleteJob: (id) => request(`/api/jobs/${id}`, { method: 'DELETE' }),
  match: (resume_id, job_id) => request('/api/match', { method: 'POST', body: { resume_id, job_id } }),

  runAgent: (body) => request('/api/agent/run', { method: 'POST', body }),
  applications: (params = {}) => request(`/api/applications?${new URLSearchParams(params)}`),
  track: (body) => request('/api/applications', { method: 'POST', body }),
  updateApplication: (id, body) => request(`/api/applications/${id}`, { method: 'PATCH', body }),
  deleteApplication: (id) => request(`/api/applications/${id}`, { method: 'DELETE' }),
}
