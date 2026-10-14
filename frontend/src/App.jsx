import { useEffect, useState } from 'react'
import LoginPage from './pages/LoginPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'
import DashboardPage from './pages/DashboardPage.jsx'
import { getCurrentUser } from './services/authApi.js'
import { clearSession, getStoredToken, getStoredUser, saveSession } from './utils/authSession.js'

function getCurrentPage() {
  if (window.location.pathname === '/register') return 'register'
  if (window.location.pathname === '/dashboard') {
    if (getStoredToken()) return 'dashboard'
    window.history.replaceState({}, '', '/')
  }
  return 'login'
}

function App() {
  const [currentPage, setCurrentPage] = useState(getCurrentPage)
  const [currentUser, setCurrentUser] = useState(getStoredUser)
  const [checkingSession, setCheckingSession] = useState(getCurrentPage() === 'dashboard')

  useEffect(() => {
    const handlePopState = () => {
      const nextPage = getCurrentPage()
      setCheckingSession(nextPage === 'dashboard')
      setCurrentPage(nextPage)
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  useEffect(() => {
    const titles = {
      register: 'TamperVision — Create Investigator Account',
      dashboard: 'TamperVision — Mission Control',
      login: 'TamperVision — Secure Investigator Login',
    }
    document.title = titles[currentPage]
  }, [currentPage])

  useEffect(() => {
    if (currentPage !== 'dashboard') return

    getCurrentUser(getStoredToken())
      .then((user) => {
        setCurrentUser(user)
        sessionStorage.setItem('tampervision_user', JSON.stringify(user))
      })
      .catch(() => {
        clearSession()
        setCurrentUser(null)
        window.history.replaceState({}, '', '/')
        setCurrentPage('login')
      })
      .finally(() => setCheckingSession(false))
  }, [currentPage])

  const navigate = (path) => {
    if (window.location.pathname !== path) {
      window.history.pushState({}, '', path)
    }
    const nextPage = path === '/register' ? 'register' : path === '/dashboard' ? 'dashboard' : 'login'
    setCheckingSession(nextPage === 'dashboard')
    setCurrentPage(nextPage)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleAuthenticated = (auth) => {
    saveSession(auth)
    setCurrentUser(auth.user)
    navigate('/dashboard')
  }

  const handleLogout = () => {
    clearSession()
    setCurrentUser(null)
    navigate('/')
  }

  if (checkingSession) {
    return (
      <main className="grid min-h-screen place-items-center bg-slate-50">
        <div className="text-center">
          <span className="mx-auto block h-9 w-9 animate-spin rounded-full border-2 border-blue-100 border-t-blue-600" />
          <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">Verifying secure session</p>
        </div>
      </main>
    )
  }

  if (currentPage === 'dashboard' && currentUser) {
    return <DashboardPage user={currentUser} onLogout={handleLogout} />
  }

  if (currentPage === 'register') {
    return <RegisterPage onNavigate={navigate} />
  }

  return <LoginPage onNavigate={navigate} onAuthenticated={handleAuthenticated} />
}

export default App
