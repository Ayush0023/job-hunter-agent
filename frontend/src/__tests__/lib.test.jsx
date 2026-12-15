import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import ScoreRing from '../components/ScoreRing'
import { scoreBand, statusLabel, timeAgo } from '../lib/format'
import { ApiError, request } from '../lib/api'

describe('format helpers', () => {
  it('bands scores at 45 and 70', () => {
    expect(scoreBand(70).key).toBe('strong')
    expect(scoreBand(69.9).key).toBe('fair')
    expect(scoreBand(45).key).toBe('fair')
    expect(scoreBand(10).key).toBe('weak')
  })
  it('labels statuses and times', () => {
    expect(statusLabel('interview')).toBe('Interview')
    expect(timeAgo(new Date(Date.now() - 2 * 3600e3).toISOString())).toBe('2h ago')
  })
})

describe('ScoreRing', () => {
  it('shows the rounded score with an accessible label', () => {
    render(<ScoreRing score={86.6} />)
    expect(screen.getByText('87')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /Match score 87 out of 100, Strong match/ })).toBeInTheDocument()
  })
})

describe('api client', () => {
  it('gives a friendly message when the backend is down', async () => {
    globalThis.fetch = vi.fn(() => Promise.reject(new TypeError('Failed to fetch')))
    await expect(request('/api/health')).rejects.toThrow(/Cannot reach the server/)
  })
  it('turns FastAPI validation errors into readable text', async () => {
    globalThis.fetch = vi.fn(async () => new Response(JSON.stringify({ detail: [{ loc: ['body', 'text'], msg: 'too short' }] }), { status: 422 }))
    const err = await request('/api/resumes/text', { method: 'POST', body: { text: 'x' } }).catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(422)
    expect(err.message).toBe('text: too short')
  })
})
