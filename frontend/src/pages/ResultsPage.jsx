import { useEffect, useState } from 'react'
import { Download, FileSearch, Flame, ShieldCheck, ShieldAlert } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import EmptyState from '../components/dashboard/EmptyState.jsx'
import PageHeader from '../components/dashboard/PageHeader.jsx'
import useProtectedAsset from '../hooks/useProtectedAsset.js'
import { downloadAsset, getAnalysis, listAnalyses } from '../services/analysisApi.js'

const percent = (value) => (value == null ? '—' : `${(value * 100).toFixed(1)}%`)

export default function ResultsPage() {
  const [searchParams] = useSearchParams()
  const analysisId = searchParams.get('id')
  const [analyses, setAnalyses] = useState([])
  const [selected, setSelected] = useState(null)
  const [error, setError] = useState('')
  const { url: originalUrl } = useProtectedAsset(selected?.original_url)

  useEffect(() => {
    const request = analysisId ? getAnalysis(analysisId) : listAnalyses()
    request
      .then((value) => analysisId ? setSelected(value) : setAnalyses(value))
      .catch((requestError) => setError(requestError.message))
  }, [analysisId])

  if (!analysisId && !error && analyses.length === 0) {
    return (
      <>
        <PageHeader eyebrow="Case library" title="Analysis results" description="Completed forensic checks and their model-generated verdicts." />
        <EmptyState icon={FileSearch} title="No analysis results yet" description="Upload an image to create your first real result." actionLabel="Start an analysis" actionTo="/upload" />
      </>
    )
  }

  if (!analysisId) {
    return (
      <>
        <PageHeader eyebrow="Case library" title="Analysis results" description="Every row comes from your authenticated database records." />
        {error && <p className="mb-4 rounded-lg bg-red-50 p-4 text-sm text-red-600">{error}</p>}
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
          <div className="divide-y divide-slate-100">
            {analyses.map((analysis) => (
              <Link key={analysis.id} to={`/results?id=${analysis.id}`} className="grid gap-3 p-5 transition hover:bg-slate-50 sm:grid-cols-[minmax(0,1fr)_130px_130px_120px] sm:items-center">
                <div><p className="truncate text-sm font-bold text-slate-800">{analysis.original_filename}</p><p className="mt-1 font-mono text-[9px] text-slate-400">{new Date(analysis.created_at).toLocaleString()}</p></div>
                <span className={`w-fit rounded-full px-3 py-1 text-[9px] font-bold uppercase ${analysis.verdict === 'manipulated' ? 'bg-red-50 text-red-600' : analysis.verdict === 'authentic' ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'}`}>{analysis.verdict || analysis.status}</span>
                <p className="text-xs font-semibold text-slate-600">Confidence {percent(analysis.confidence)}</p>
                <p className="text-xs text-blue-600">Open result →</p>
              </Link>
            ))}
          </div>
        </section>
      </>
    )
  }

  if (!selected) return <p className="text-sm text-slate-500">{error || 'Loading result…'}</p>
  if (selected.status !== 'completed') {
    return <EmptyState icon={FileSearch} title={`Analysis is ${selected.status}`} description={selected.error_message || 'The result is not ready yet.'} actionLabel="View processing" actionTo={`/processing?id=${selected.id}`} />
  }
  const manipulated = selected.verdict === 'manipulated'
  const VerdictIcon = manipulated ? ShieldAlert : ShieldCheck
  return (
    <>
      <PageHeader eyebrow="Analysis result" title={selected.original_filename} description="AI-assisted result. Review the heatmap and limitation notice before drawing conclusions.">
        <Link to="/results" className="text-[10px] font-bold text-blue-600">← Case library</Link>
      </PageHeader>
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
        <section className="grid min-h-[460px] place-items-center overflow-hidden rounded-xl bg-slate-950 p-5">
          {originalUrl ? <img src={originalUrl} alt={selected.original_filename} className="max-h-[680px] max-w-full rounded-lg object-contain" /> : <p className="text-sm text-slate-400">Loading protected image…</p>}
        </section>
        <aside className="space-y-5">
          <section className={`rounded-xl border p-6 ${manipulated ? 'border-red-200 bg-red-50' : 'border-emerald-200 bg-emerald-50'}`}>
            <VerdictIcon size={26} className={manipulated ? 'text-red-600' : 'text-emerald-600'} />
            <p className="mt-4 dashboard-kicker">Model verdict</p>
            <h3 className={`mt-2 text-2xl font-extrabold capitalize ${manipulated ? 'text-red-700' : 'text-emerald-700'}`}>{selected.verdict}</h3>
            <p className="mt-2 text-sm text-slate-600">Confidence {percent(selected.confidence)}</p>
          </section>
          <section className="rounded-xl border border-slate-200 bg-white p-5">
            <dl className="space-y-4 text-xs">
              <div className="flex justify-between gap-4"><dt className="text-slate-500">Manipulation probability</dt><dd className="font-bold">{percent(selected.manipulated_probability)}</dd></div>
              <div className="flex justify-between gap-4"><dt className="text-slate-500">Candidate edited area</dt><dd className="font-bold">{selected.edited_percent?.toFixed(2)}%</dd></div>
              <div className="flex justify-between gap-4"><dt className="text-slate-500">Analysis ID</dt><dd className="max-w-[170px] truncate font-mono text-[9px]">{selected.id}</dd></div>
            </dl>
            <div className="mt-5 grid gap-3">
              <Link to={`/heatmap?id=${selected.id}`} className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-blue-600 text-[11px] font-bold text-white hover:bg-blue-700"><Flame size={14} /> Inspect heatmap</Link>
              <button type="button" onClick={() => downloadAsset(selected.report_url, `TamperVision-${selected.id}.pdf`)} className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-slate-200 text-[11px] font-bold text-slate-600 hover:bg-slate-50"><Download size={14} /> Download PDF report</button>
            </div>
          </section>
          <p className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-[11px] leading-5 text-amber-800">This is an AI-assisted screening result, not conclusive forensic or legal proof. A human should review the original image and highlighted regions.</p>
        </aside>
      </div>
    </>
  )
}
