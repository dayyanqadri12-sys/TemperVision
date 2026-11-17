import { FileText, ScanSearch, Target, TriangleAlert } from 'lucide-react'
import { useOutletContext } from 'react-router-dom'
import DetectionTrends from '../components/dashboard/DetectionTrends.jsx'
import ForgeryBreakdown from '../components/dashboard/ForgeryBreakdown.jsx'
import MetricCard from '../components/dashboard/MetricCard.jsx'
import PageHeader from '../components/dashboard/PageHeader.jsx'
import QuickActions from '../components/dashboard/QuickActions.jsx'
import RecentAnalyses from '../components/dashboard/RecentAnalyses.jsx'

export default function DashboardPage() {
  const { user } = useOutletContext()

  return (
    <>
      <PageHeader
        eyebrow="Forensic operations overview"
        title={`Welcome back, ${user.full_name.split(' ')[0]}`}
        description="Your workspace is ready. Analysis statistics will update only after the image-processing phase is implemented."
      >
        <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-emerald-600">
          <span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-emerald-500" />Local system online
        </p>
      </PageHeader>

      <section aria-label="Analysis summary" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Total analyses" value="0" icon={ScanSearch} detail="No records" />
        <MetricCard label="Manipulated found" value="0" icon={TriangleAlert} tone="red" detail="No records" />
        <MetricCard label="Reports generated" value="0" icon={FileText} detail="No reports" />
        <MetricCard label="Avg confidence score" value="—" icon={Target} detail="Not available" />
      </section>

      <div className="mt-5"><DetectionTrends /></div>

      <div className="mt-5 grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_285px]">
        <RecentAnalyses />
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-1"><QuickActions /><ForgeryBreakdown /></div>
      </div>
    </>
  )
}
