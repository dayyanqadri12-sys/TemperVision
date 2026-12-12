import { useEffect, useState } from 'react'
import { FileText, ScanSearch, Target, TriangleAlert } from 'lucide-react'
import { useOutletContext } from 'react-router-dom'
import DetectionTrends from '../components/dashboard/DetectionTrends.jsx'
import ForgeryBreakdown from '../components/dashboard/ForgeryBreakdown.jsx'
import MetricCard from '../components/dashboard/MetricCard.jsx'
import PageHeader from '../components/dashboard/PageHeader.jsx'
import QuickActions from '../components/dashboard/QuickActions.jsx'
import RecentAnalyses from '../components/dashboard/RecentAnalyses.jsx'
import { getDashboardSummary } from '../services/analysisApi.js'

export default function DashboardPage() {
  const { user } = useOutletContext()
  const [summary, setSummary] = useState({ total_analyses: 0, manipulated_found: 0, authentic_found: 0, reports_generated: 0, average_confidence: null, processing: 0, failed: 0, trends: [], recent: [] })
  const [error, setError] = useState('')
  useEffect(() => {
    getDashboardSummary().then(setSummary).catch((requestError) => setError(requestError.message))
  }, [])

  return (
    <>
      <PageHeader
        eyebrow="Forensic operations overview"
        title={`Welcome back, ${user.full_name.split(' ')[0]}`}
        description="Your private workspace summarizes real analyses stored by the FastAPI backend."
      >
        <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-emerald-600">
          <span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-emerald-500" />Local system online
        </p>
      </PageHeader>

      <section aria-label="Analysis summary" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Total analyses" value={String(summary.total_analyses)} icon={ScanSearch} detail={`${summary.processing} processing`} />
        <MetricCard label="Manipulated found" value={String(summary.manipulated_found)} icon={TriangleAlert} tone="red" detail={`${summary.authentic_found} authentic`} />
        <MetricCard label="Reports generated" value={String(summary.reports_generated)} icon={FileText} detail="PDF evidence" />
        <MetricCard label="Avg confidence score" value={summary.average_confidence == null ? '—' : `${(summary.average_confidence * 100).toFixed(1)}%`} icon={Target} detail={summary.failed ? `${summary.failed} failed` : 'Completed'} />
      </section>

      {error && <p className="mt-4 rounded-lg bg-red-50 p-3 text-xs text-red-600">{error}</p>}

      <div className="mt-5"><DetectionTrends trends={summary.trends} /></div>

      <div className="mt-5 grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_285px]">
        <RecentAnalyses analyses={summary.recent} />
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-1"><QuickActions /><ForgeryBreakdown authentic={summary.authentic_found} manipulated={summary.manipulated_found} /></div>
      </div>
    </>
  )
}
