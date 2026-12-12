import { FileSearch } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function RecentAnalyses({ analyses = [] }) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
        <div>
          <p className="dashboard-kicker">Recent analyses</p>
          <h2 className="mt-1 text-sm font-bold text-slate-900">Latest forensic checks</h2>
        </div>
        <Link to="/results" className="text-[10px] font-bold text-blue-600 hover:text-blue-800">View all</Link>
      </div>
      {analyses.length === 0 ? <div className="grid min-h-[230px] place-items-center px-6 py-10 text-center">
        <div>
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-xl bg-slate-50 text-slate-400"><FileSearch size={21} /></span>
          <p className="mt-4 text-sm font-bold text-slate-700">No analyses recorded</p>
          <p className="mt-1 text-xs leading-5 text-slate-500">Your completed forensic checks will be listed here.</p>
          <Link to="/upload" className="mt-4 inline-flex text-[10px] font-bold text-blue-600 hover:text-blue-800">Prepare a new analysis →</Link>
        </div>
      </div> : <div className="divide-y divide-slate-100">{analyses.map((analysis) => <Link key={analysis.id} to={`/results?id=${analysis.id}`} className="grid grid-cols-[minmax(0,1fr)_100px_90px] items-center gap-3 px-5 py-4 hover:bg-slate-50"><p className="truncate text-xs font-semibold text-slate-700">{analysis.original_filename}</p><span className={`w-fit rounded-full px-2 py-1 text-[8px] font-bold uppercase ${analysis.verdict === 'manipulated' ? 'bg-red-50 text-red-600' : analysis.verdict === 'authentic' ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'}`}>{analysis.verdict || analysis.status}</span><p className="text-right text-[9px] text-slate-400">{analysis.confidence == null ? '—' : `${(analysis.confidence * 100).toFixed(1)}%`}</p></Link>)}</div>}
    </section>
  )
}
