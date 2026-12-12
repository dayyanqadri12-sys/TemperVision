import { useEffect, useState } from 'react'
import { Download, Files } from 'lucide-react'
import EmptyState from '../components/dashboard/EmptyState.jsx'
import PageHeader from '../components/dashboard/PageHeader.jsx'
import { downloadAsset, listAnalyses } from '../services/analysisApi.js'

export default function ReportsPage() {
  const [reports, setReports] = useState([])
  const [error, setError] = useState('')
  useEffect(() => {
    listAnalyses()
      .then((items) => setReports(items.filter((item) => item.report_url)))
      .catch((requestError) => setError(requestError.message))
  }, [])

  if (reports.length === 0) {
    return <><PageHeader eyebrow="Evidence documentation" title="Forensic reports" description="Download reports produced from completed analyses." /><EmptyState icon={Files} title="No reports generated" description={error || 'A PDF report is generated automatically after each completed analysis.'} actionLabel="Start an analysis" actionTo="/upload" /></>
  }
  return (
    <>
      <PageHeader eyebrow="Evidence documentation" title="Forensic reports" description="Reports include the verdict, confidence, estimated edited area and an important limitations notice." />
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="divide-y divide-slate-100">
          {reports.map((report) => (
            <div key={report.id} className="flex flex-wrap items-center justify-between gap-4 p-5">
              <div><p className="text-sm font-bold text-slate-800">{report.original_filename}</p><p className="mt-1 font-mono text-[9px] text-slate-400">{new Date(report.completed_at).toLocaleString()} · {report.verdict}</p></div>
              <button type="button" onClick={() => downloadAsset(report.report_url, `TamperVision-${report.id}.pdf`)} className="inline-flex h-9 items-center gap-2 rounded-lg border border-slate-200 px-4 text-[10px] font-bold text-slate-600 hover:bg-slate-50"><Download size={14} /> Download PDF</button>
            </div>
          ))}
        </div>
      </section>
    </>
  )
}
