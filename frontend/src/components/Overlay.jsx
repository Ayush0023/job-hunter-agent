import { useEffect, useRef } from 'react'
import { X } from 'lucide-react'

function useEscape(onClose) {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = prev }
  }, [onClose])
}

function Head({ title, subtitle, onClose }) {
  return (
    <div className="overlay-head">
      <div>
        <h2>{title}</h2>
        {subtitle && <div className="muted" style={{ marginTop: 4 }}>{subtitle}</div>}
      </div>
      <button className="btn ghost icon-btn" onClick={onClose} aria-label="Close"><X size={18} /></button>
    </div>
  )
}

export function Modal({ title, subtitle, onClose, children, wide }) {
  useEscape(onClose)
  const ref = useRef(null)
  useEffect(() => { ref.current?.focus() }, [])
  return (
    <>
      <div className="overlay" onClick={onClose} />
      <div className={`modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={ref}>
        <Head title={title} subtitle={subtitle} onClose={onClose} />
        <div className="stack" style={{ gap: 16, marginTop: 16 }}>{children}</div>
      </div>
    </>
  )
}

export function Drawer({ title, subtitle, onClose, children }) {
  useEscape(onClose)
  const ref = useRef(null)
  useEffect(() => { ref.current?.focus() }, [])
  return (
    <>
      <div className="overlay" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={ref}>
        <Head title={title} subtitle={subtitle} onClose={onClose} />
        {children}
      </aside>
    </>
  )
}
