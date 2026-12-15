import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { vi } from 'vitest'
import { AppProvider } from '../lib/AppContext'
import App from '../App'

export const STATS = {
  total_jobs: 2, total_resumes: 1, total_applications: 1,
  by_status: { saved: 1, applied: 0, interview: 0, offer: 0, rejected: 0 },
  average_match: 80, response_rate: null,
  recent_activity: Array.from({ length: 14 }, (_, i) => ({ date: `2026-12-${String(i + 1).padStart(2, '0')}`, applied: i % 3 })),
}
export const RESUME = { id: 1, filename: 'cv.pdf', name: 'Priya Sharma', headline: 'Python developer', skills: ['Python', 'FastAPI'],
  experience: [], projects: [], education: [], years_experience: 0, extracted_by: 'rules', created_at: '2026-12-15T10:00:00Z' }
export const JOB = { id: 7, source: 'manual', title: 'Backend Engineer', company: 'Acme', location: 'Remote', job_type: '', remote: true,
  url: '', salary: '', skills: ['Python', 'Docker'], tags: [], posted_at: null, created_at: '2026-12-15T10:00:00Z' }
export const MATCH = { score: 82, label: 'strong', skill_score: 0.8, semantic_score: 0.7, experience_score: 1, matched_skills: ['Python'],
  missing_skills: ['Docker'], missing_preferred: [], required_years: 0, explanation: 'Good fit.' }

export function mockApi(routes) {
  const fetchMock = vi.fn(async (url, opts = {}) => {
    const path = String(url).split('?')[0]
    const key = `${opts.method || 'GET'} ${path}`
    const hit = routes[key] ?? routes[path]
    if (hit === undefined) return new Response(JSON.stringify({ detail: 'Not found' }), { status: 404 })
    const body = typeof hit === 'function' ? hit(opts) : hit
    return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
  })
  globalThis.fetch = fetchMock
  return fetchMock
}

export function renderApp(path = '/') {
  return render(<MemoryRouter initialEntries={[path]}><AppProvider><App /></AppProvider></MemoryRouter>)
}
