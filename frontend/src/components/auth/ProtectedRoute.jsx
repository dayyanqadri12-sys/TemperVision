import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { getStoredToken } from '../../utils/authSession.js'

export default function ProtectedRoute({ user }) {
  const location = useLocation()

  if (!user || !getStoredToken()) {
    return <Navigate to="/" replace state={{ from: location.pathname }} />
  }

  return <Outlet />
}
