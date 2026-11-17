import { Outlet, useLocation } from 'react-router-dom'
import DashboardMobileNav from '../dashboard/DashboardMobileNav.jsx'
import DashboardSidebar from '../dashboard/DashboardSidebar.jsx'
import DashboardTopbar from '../dashboard/DashboardTopbar.jsx'

const pageNames = {
  '/dashboard': 'Mission Control',
  '/upload': 'New Analysis',
  '/processing': 'Processing Queue',
  '/results': 'Analysis Results',
  '/heatmap': 'Heatmaps',
  '/reports': 'Reports',
  '/settings': 'Settings',
  '/support': 'Support',
  '/profile': 'Investigator Profile',
}

export default function DashboardLayout({ user, onLogout }) {
  const location = useLocation()

  return (
    <div className="flex min-h-screen bg-[#f6f8fc]">
      <DashboardSidebar user={user} onLogout={onLogout} />
      <div className="min-w-0 flex-1">
        <DashboardTopbar user={user} pageTitle={pageNames[location.pathname] || 'TamperVision'} />
        <DashboardMobileNav />
        <main className="mx-auto max-w-[1500px] p-5 sm:p-7 xl:p-9">
          <Outlet context={{ user, onLogout }} />
        </main>
      </div>
    </div>
  )
}
