import { FileSearch } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function RecentAnalyses() {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
        <div>
          <p className="dashboard-kicker">Recent analyses</p>
          <h2 className="mt-1 text-sm font-bold text-slate-900">Latest forensic checks</h2>
        </div>
        <Link to="/results" className="text-[10px] font-bold text-blue-600 hover:text-blue-800">View all</Link>
      </div>
      <div className="grid min-h-[230px] place-items-center px-6 py-10 text-center">
        <div>
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-xl bg-slate-50 text-slate-400"><FileSearch size={21} /></span>
          <p className="mt-4 text-sm font-bold text-slate-700">No analyses recorded</p>
          <p className="mt-1 text-xs leading-5 text-slate-500">Your completed forensic checks will be listed here.</p>
          <Link to="/upload" className="mt-4 inline-flex text-[10px] font-bold text-blue-600 hover:text-blue-800">Prepare a new analysis →</Link>
        </div>
      </div>
    </section>
  )
}
