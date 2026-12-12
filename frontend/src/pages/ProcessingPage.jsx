import { useEffect, useState } from 'react'
import { CircleCheck, CircleX, Cpu, LoaderCircle } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import EmptyState from '../components/dashboard/EmptyState.jsx'
import PageHeader from '../components/dashboard/PageHeader.jsx'
import { getAnalysis } from '../services/analysisApi.js'

export default function ProcessingPage() {
  const [searchParams] = useSearchParams()
  const analysisId = searchParams.get('id')
  const [analysis, setAnalysis] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!analysisId) return undefined
    let active = true
    let timer
    const poll = async () => {
      try {
        const current = await getAnalysis(analysisId)
        if (!active) return
        setAnalysis(current)
        if (current.status === 'queued' || current.status === 'processing') {
          timer = window.setTimeout(poll, 2000)
        }
      } catch (requestError) {
        if (active) setError(requestError.message)
      }
    }
    poll()
    return () => { active = false; window.clearTimeout(timer) }
  }, [analysisId])

  if (!analysisId) {
    return (
      <>
        <PageHeader eyebrow="Processing queue" title="Active image analyses" description="Track a submitted image while the AI models process it." />
        <EmptyState icon={Cpu} title="No analysis selected" description="Submit an image to begin a new analysis." actionLabel="Choose an image" actionTo="/upload" />
      </>
    )
  }

  const finished = analysis?.status === 'completed'
  const failed = analysis?.status === 'failed'
  return (
    <>
      <PageHeader eyebrow="Processing queue" title="AI analysis status" description="Classification and heatmap generation run on the local FastAPI server." />
      <section className="mx-auto max-w-3xl rounded-xl border border-slate-200 bg-white p-8 text-center">
        <span className={`mx-auto grid h-16 w-16 place-items-center rounded-2xl ${failed ? 'bg-red-50 text-red-600' : finished ? 'bg-emerald-50 text-emerald-600' : 'bg-blue-50 text-blue-600'}`}>
          {failed ? <CircleX size={28} /> : finished ? <CircleCheck size={28} /> : <LoaderCircle size={28} className="animate-spin" />}
        </span>
        <p className="mt-5 font-mono text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400">{analysis?.status || 'connecting'}</p>
        <h3 className="mt-2 text-lg font-bold text-slate-900">{analysis?.original_filename || 'Loading analysis…'}</h3>
        {!finished && !failed && <p className="mt-3 text-sm leading-6 text-slate-500">The image-level classifier and pixel-level localizer are running. Keep this page open; status updates automatically.</p>}
        {failed && <p className="mt-3 text-sm text-red-600">{analysis?.error_message || error || 'Analysis failed.'}</p>}
        {error && !failed && <p className="mt-3 text-sm text-red-600">{error}</p>}
        {finished && (
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link to={`/results?id=${analysis.id}`} className="inline-flex h-10 items-center rounded-lg bg-blue-600 px-5 text-[11px] font-bold text-white hover:bg-blue-700">View result</Link>
            <Link to={`/heatmap?id=${analysis.id}`} className="inline-flex h-10 items-center rounded-lg border border-slate-200 px-5 text-[11px] font-bold text-slate-600 hover:bg-slate-50">View heatmap</Link>
          </div>
        )}
      </section>
    </>
  )
}
