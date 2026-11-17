import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import ProtectedRoute from './components/auth/ProtectedRoute.jsx'
import DashboardLayout from './components/layout/DashboardLayout.jsx'
import DashboardPage from './pages/DashboardPage.jsx'
import HeatmapPage from './pages/HeatmapPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import ProcessingPage from './pages/ProcessingPage.jsx'
import ProfilePage from './pages/ProfilePage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'
import ReportsPage from './pages/ReportsPage.jsx'
import ResultsPage from './pages/ResultsPage.jsx'
import SettingsPage from './pages/SettingsPage.jsx'
import SupportPage from './pages/SupportPage.jsx'
import UploadPage from './pages/UploadPage.jsx'
import { getCurrentUser } from './services/authApi.js'
import { clearSession, getStoredToken, getStoredUser, saveSession } from './utils/authSession.js'

const pageTitles = {
  '/': 'TamperVision — Secure Investigator Login',
  '/register': 'TamperVision — Create Investigator Account',
  '/dashboard': 'TamperVision — Mission Control',
  '/upload': 'TamperVision — New Analysis',
  '/processing': 'TamperVision — Processing Queue',
  '/results': 'TamperVision — Analysis Results',
  '/heatmap': 'TamperVision — Heatmaps',
  '/reports': 'TamperVision — Reports',
  '/settings': 'TamperVision — Settings',
  '/support': 'TamperVision — Support',
  '/profile': 'TamperVision — Profile',
}

function SessionCheck() {
  return (
    <main className="grid min-h-screen place-items-center bg-slate-50">
      <div className="text-center">
        <span className="mx-auto block h-9 w-9 animate-spin rounded-full border-2 border-blue-100 border-t-blue-600" />
        <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">Verifying secure session</p>
      </div>
    </main>
  )
}

function App() {
  const navigate = useNavigate()
  const location = useLocation()
  const [currentUser, setCurrentUser] = useState(getStoredUser)
  const [checkingSession, setCheckingSession] = useState(Boolean(getStoredToken()))

  useEffect(() => {
    document.title = pageTitles[location.pathname] || 'TamperVision'
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [location.pathname])

  useEffect(() => {
    const token = getStoredToken()
    if (!token) {
      return
    }

    getCurrentUser(token)
      .then((user) => {
        setCurrentUser(user)
        sessionStorage.setItem('tampervision_user', JSON.stringify(user))
      })
      .catch(() => {
        clearSession()
        setCurrentUser(null)
      })
      .finally(() => setCheckingSession(false))
  }, [])

  const handleAuthenticated = (auth) => {
    saveSession(auth)
    setCurrentUser(auth.user)
    navigate('/dashboard', { replace: true })
  }

  const handleLogout = () => {
    clearSession()
    setCurrentUser(null)
    navigate('/', { replace: true })
  }

  const hasSession = Boolean(currentUser && getStoredToken())

  if (checkingSession) return <SessionCheck />

  return (
    <Routes>
      <Route
        path="/"
        element={hasSession ? <Navigate to="/dashboard" replace /> : <LoginPage onNavigate={navigate} onAuthenticated={handleAuthenticated} />}
      />
      <Route
        path="/register"
        element={hasSession ? <Navigate to="/dashboard" replace /> : <RegisterPage onNavigate={navigate} />}
      />

      <Route element={<ProtectedRoute user={currentUser} />}>
        <Route element={<DashboardLayout user={currentUser} onLogout={handleLogout} />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/processing" element={<ProcessingPage />} />
          <Route path="/results" element={<ResultsPage />} />
          <Route path="/heatmap" element={<HeatmapPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/support" element={<SupportPage />} />
          <Route path="/profile" element={<ProfilePage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to={hasSession ? '/dashboard' : '/'} replace />} />
    </Routes>
  )
}

export default App
