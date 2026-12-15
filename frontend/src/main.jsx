import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, HashRouter } from 'react-router-dom'
import { AppProvider } from './lib/AppContext'
import App from './App'
import './styles.css'

// The demo build is a single static file, so it uses #/ links.
const Router = import.meta.env.VITE_DEMO === '1' ? HashRouter : BrowserRouter

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Router>
      <AppProvider>
        <App />
      </AppProvider>
    </Router>
  </StrictMode>,
)
