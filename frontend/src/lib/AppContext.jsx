import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { CheckCircle2, AlertTriangle, X } from 'lucide-react'
import { api } from './api'

const AppContext = createContext(null)

export function AppProvider({ children }) {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || 'dark')
  const [resumes, setResumes] = useState([])
  const [resumesLoaded, setResumesLoaded] = useState(false)
  const [activeId, setActiveId] = useState(() => Number(localStorage.getItem('jha-resume')) || null)
  const [toasts, setToasts] = useState([])
  const [version, setVersion] = useState(0) // bump to tell pages that data changed
  const [ask, setAsk] = useState(null) // in-app confirm dialog (window.confirm is blocked in some frames)

  const confirm = useCallback((message, action = 'Delete') => new Promise((resolve) => setAsk({ message, action, resolve })), [])
  const answer = (ok) => { ask?.resolve(ok); setAsk(null) }

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('jha-theme', theme)
  }, [theme])

  const toast = useCallback((message, type = 'success') => {
    const id = Math.random().toString(36).slice(2)
    setToasts((t) => [...t, { id, message, type }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), type === 'error' ? 7000 : 3500)
  }, [])

  const loadResumes = useCallback(async () => {
    try {
      const list = await api.resumes()
      setResumes(list)
      setActiveId((cur) => (list.some((r) => r.id === cur) ? cur : list[0]?.id ?? null))
    } catch (e) {
      toast(e.message, 'error')
    } finally {
      setResumesLoaded(true)
    }
  }, [toast])

  useEffect(() => { loadResumes() }, [loadResumes])
  useEffect(() => {
    if (activeId) localStorage.setItem('jha-resume', String(activeId))
  }, [activeId])

  const value = useMemo(() => ({
    theme, toggleTheme: () => setTheme((t) => (t === 'dark' ? 'light' : 'dark')),
    resumes, resumesLoaded, activeId, setActiveId, loadResumes,
    activeResume: resumes.find((r) => r.id === activeId) || null,
    toast, confirm, version, refresh: () => setVersion((v) => v + 1),
  }), [theme, resumes, resumesLoaded, activeId, loadResumes, toast, confirm, version])

  return (
    <AppContext.Provider value={value}>
      {children}
      {ask && (
        <>
          <div className="overlay" style={{ zIndex: 55 }} onClick={() => answer(false)} />
          <div className="modal" role="alertdialog" aria-modal="true" aria-label="Please confirm" style={{ width: 'min(420px, calc(100vw - 32px))', zIndex: 56 }}
            onKeyDown={(e) => e.key === 'Escape' && answer(false)}>
            <h3>Are you sure?</h3>
            <p className="muted" style={{ margin: '8px 0 20px' }}>{ask.message}</p>
            <div className="row" style={{ justifyContent: 'flex-end' }}>
              <button className="btn ghost" autoFocus onClick={() => answer(false)}>Cancel</button>
              <button className="btn primary" style={{ background: 'var(--weak)', borderColor: 'var(--weak)' }} onClick={() => answer(true)}>{ask.action}</button>
            </div>
          </div>
        </>
      )}
      <div className="toasts" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.type}`}>
            {t.type === 'error' ? <AlertTriangle size={18} /> : <CheckCircle2 size={18} />}
            <div style={{ flex: 1 }}>{t.message}</div>
            <button className="btn ghost icon-btn" style={{ width: 24, height: 24, border: 0 }} aria-label="Close"
              onClick={() => setToasts((all) => all.filter((x) => x.id !== t.id))}><X size={14} /></button>
          </div>
        ))}
      </div>
    </AppContext.Provider>
  )
}

export const useApp = () => useContext(AppContext)
