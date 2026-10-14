import { FileText, ScanSearch, Target, TriangleAlert } from 'lucide-react'
import DashboardSidebar from '../components/dashboard/DashboardSidebar.jsx'
import DashboardTopbar from '../components/dashboard/DashboardTopbar.jsx'
import DetectionTrends from '../components/dashboard/DetectionTrends.jsx'
import ForgeryBreakdown from '../components/dashboard/ForgeryBreakdown.jsx'
import MetricCard from '../components/dashboard/MetricCard.jsx'
import QuickActions from '../components/dashboard/QuickActions.jsx'
import RecentAnalyses from '../components/dashboard/RecentAnalyses.jsx'

export default function DashboardPage({ user, onLogout }) {
  return (
    <div className="flex min-h-screen bg-[#f6f8fc]">
      <DashboardSidebar user={user} onLogout={onLogout} />
      <div className="min-w-0 flex-1">
        <DashboardTopbar user={user} />
        <main className="mx-auto max-w-[1500px] p-5 sm:p-7 xl:p-9">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
            <div>
              <p className="dashboard-kicker">Forensic operations overview</p>
              <h2 className="mt-1 text-lg font-bold tracking-[-0.02em] text-slate-900">Welcome back, {user.full_name.split(' ')[0]}</h2>
            </div>
            <p className="font-mono text-[8px] font-semibold uppercase tracking-[0.12em] text-emerald-600"><span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-emerald-500" />All systems operational</p>
          </div>

          <section aria-label="Analysis summary" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard label="Total analyses" value="1,284" icon={ScanSearch} detail="↗ +12%" />
            <MetricCard label="Manipulated found" value="242" icon={TriangleAlert} tone="red" detail="18.8% ratio" />
            <MetricCard label="Reports generated" value="89" icon={FileText} detail="This week" />
            <MetricCard label="Avg confidence score" value="94.2%" icon={Target} progress="94.2%" />
          </section>

          <div className="mt-5"><DetectionTrends /></div>

          <div className="mt-5 grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_285px]">
            <RecentAnalyses />
            <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-1"><QuickActions /><ForgeryBreakdown /></div>
          </div>
        </main>
      </div>
    </div>
  )
}
