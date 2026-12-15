import { NavLink } from 'react-router-dom'
import { Briefcase, FileText, KanbanSquare, LayoutDashboard, Moon, Settings, Sun, Target } from 'lucide-react'
import { useApp } from '../lib/AppContext'

const LINKS = [
  ['/', 'Dashboard', LayoutDashboard],
  ['/matches', 'Job matches', Target],
  ['/resume', 'My resume', FileText],
  ['/tracker', 'Applications', KanbanSquare],
  ['/settings', 'AI settings', Settings],
]

export default function Sidebar() {
  const { theme, toggleTheme, resumes, activeId, setActiveId } = useApp()
  return (
    <nav className="sidebar" aria-label="Main">
      <NavLink to="/" className="brand"><span className="brand-mark"><Briefcase size={18} /></span>Job Hunter</NavLink>
      {LINKS.map(([to, label, Icon]) => (
        <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
          <Icon size={18} />{label}
        </NavLink>
      ))}
      <div className="spacer" />
      <div className="side-foot stack" style={{ gap: 12 }}>
        {resumes.length > 0 && (
          <div className="field">
            <label htmlFor="active-resume">Active resume</label>
            <select id="active-resume" className="select" value={activeId ?? ''} onChange={(e) => setActiveId(Number(e.target.value))}>
              {resumes.map((r) => <option key={r.id} value={r.id}>{r.name || r.filename}</option>)}
            </select>
          </div>
        )}
        <button className="btn" onClick={toggleTheme} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}>
          {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}{theme === 'dark' ? 'Light mode' : 'Dark mode'}
        </button>
      </div>
      <button className="btn icon-btn mobile-top" onClick={toggleTheme} aria-label="Toggle theme">
        {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
      </button>
    </nav>
  )
}
