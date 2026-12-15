import { Route, Routes } from 'react-router-dom'
import Sidebar from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import Matches from './pages/Matches'
import Resume from './pages/Resume'
import Tracker from './pages/Tracker'
import Settings from './pages/Settings'
import { EmptyState, SkeletonCards } from './components/Common'
import Welcome from './pages/Welcome'
import { useApp } from './lib/AppContext'

export default function App() {
  const { resumes, resumesLoaded } = useApp()
  if (!resumesLoaded) return <main className="welcome" id="main"><div className="welcome-inner"><SkeletonCards /></div></main>
  if (resumes.length === 0) return <Welcome />
  return (
    <div className="app">
      <Sidebar />
      <main className="main" id="main">
        {import.meta.env.VITE_DEMO === '1' && (
          <div className="alert" style={{ marginBottom: 18 }}>Demo with sample data. Changes reset when you reload. Upload, fetch and AI need the app running on your laptop.</div>
        )}
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/matches" element={<Matches />} />
          <Route path="/resume" element={<Resume />} />
          <Route path="/tracker" element={<Tracker />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<EmptyState title="Page not found" text="That page doesn't exist." />} />
        </Routes>
      </main>
    </div>
  )
}
