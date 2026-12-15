import { beforeEach, describe, expect, it } from 'vitest'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { JOB, MATCH, RESUME, STATS, mockApi, renderApp } from './helpers'

beforeEach(() => { localStorage.clear(); document.documentElement.dataset.theme = 'dark' })

describe('App', () => {
  it('asks for a resume when there is none', async () => {
    mockApi({ '/api/resumes': [], '/api/stats': { ...STATS, total_resumes: 0 } })
    renderApp('/')
    expect(await screen.findByText('Add your resume to start')).toBeInTheDocument()
  })

  it('shows stats and ranked matches on the dashboard', async () => {
    mockApi({ '/api/resumes': [RESUME], '/api/stats': STATS, '/api/resumes/1/matches': [{ job: JOB, match: MATCH, application_status: null }] })
    renderApp('/')
    expect(await screen.findByText('Backend Engineer')).toBeInTheDocument()
    expect(screen.getByText('80%')).toBeInTheDocument()
    expect(screen.getByText(/Good afternoon|Good morning|Good evening/)).toHaveTextContent('Priya')
    expect(screen.getByText('Missing: Docker')).toBeInTheDocument()
  })

  it('toggles between dark and light mode', async () => {
    mockApi({ '/api/resumes': [], '/api/stats': STATS })
    renderApp('/')
    fireEvent.click(screen.getByRole('button', { name: 'Switch to light mode' }))
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe('light'))
    expect(localStorage.getItem('jha-theme')).toBe('light')
  })

  it('filters matches by search text', async () => {
    const other = { ...JOB, id: 8, title: 'Data Analyst', company: 'Beta' }
    mockApi({ '/api/resumes': [RESUME], '/api/resumes/1/matches': [
      { job: JOB, match: MATCH, application_status: null }, { job: other, match: { ...MATCH, score: 50 }, application_status: 'saved' }] })
    renderApp('/matches')
    expect(await screen.findByText('Data Analyst')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Search jobs'), { target: { value: 'backend' } })
    expect(screen.queryByText('Data Analyst')).not.toBeInTheDocument()
    expect(screen.getByText('1 of 2 jobs')).toBeInTheDocument()
  })

  it('shows the error and hint when the AI test fails', async () => {
    mockApi({
      '/api/resumes': [],
      '/api/llm/status': { provider: 'gemini', model: '', available: true, embedding: 'local-hash-768', error: null },
      'POST /api/llm/test': { ok: false, error: { code: 'invalid_key', message: 'Gemini rejected the API key.', hint: 'Create a new key in Google AI Studio.' } },
    })
    renderApp('/settings')
    fireEvent.click(await screen.findByRole('button', { name: /Test AI connection/ }))
    expect(await screen.findByText('Gemini rejected the API key.')).toBeInTheDocument()
    expect(screen.getByText('Create a new key in Google AI Studio.')).toBeInTheDocument()
  })

  it('moves an application with the status dropdown', async () => {
    const app = { id: 3, job_id: 7, resume_id: 1, status: 'saved', match_score: 82, matched_skills: [], missing_skills: [], cover_note: '',
      answers: [], review_notes: [], notes: '', applied_at: null, created_at: '2026-12-15T10:00:00Z', updated_at: '2026-12-15T10:00:00Z', job: JOB }
    let patched = null
    mockApi({ '/api/resumes': [], '/api/applications': [app], 'PATCH /api/applications/3': (o) => { patched = JSON.parse(o.body); return { ...app, ...patched } } })
    renderApp('/tracker')
    fireEvent.change(await screen.findByLabelText('Move Backend Engineer'), { target: { value: 'interview' } })
    await waitFor(() => expect(patched).toEqual({ status: 'interview' }))
  })
})

describe('confirm dialog', () => {
  it('asks inside the app before removing an application', async () => {
    const app = { id: 3, job_id: 7, resume_id: 1, status: 'saved', match_score: 82, matched_skills: [], missing_skills: [], cover_note: 'Hi',
      answers: [], review_notes: [], notes: '', applied_at: null, created_at: '2026-12-15T10:00:00Z', updated_at: '2026-12-15T10:00:00Z', job: JOB }
    let deleted = false
    mockApi({ '/api/resumes': [], '/api/applications': [app], 'DELETE /api/applications/3': () => { deleted = true; return {} } })
    renderApp('/tracker')
    fireEvent.click(await screen.findByText('Backend Engineer'))
    fireEvent.click(screen.getByRole('button', { name: /Remove/ }))
    expect(await screen.findByRole('alertdialog')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(deleted).toBe(false)
    fireEvent.click(screen.getByRole('button', { name: /Remove/ }))
    fireEvent.click(screen.getAllByRole('button', { name: 'Remove' }).at(-1))
    await waitFor(() => expect(deleted).toBe(true))
  })
})
