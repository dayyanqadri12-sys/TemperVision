import { Image as ImageIcon } from 'lucide-react'
import { recentAnalyses } from '../../data/dashboardData.js'

const verdictStyles = {
  Manipulated: 'bg-red-50 text-red-600 ring-red-100',
  Authentic: 'bg-emerald-50 text-emerald-600 ring-emerald-100',
  Inconclusive: 'bg-amber-50 text-amber-600 ring-amber-100',
}

export default function RecentAnalyses() {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
        <div><p className="dashboard-kicker">Recent analyses</p><h2 className="mt-1 text-sm font-bold text-slate-900">Latest forensic checks</h2></div>
        <button type="button" className="text-[10px] font-bold text-blue-600 hover:text-blue-800">View all</button>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] border-collapse text-left">
          <thead className="bg-slate-50 font-mono text-[8px] uppercase tracking-[0.1em] text-slate-400">
            <tr><th className="px-5 py-3">File name</th><th className="px-4 py-3">Verdict</th><th className="px-4 py-3 text-right">Confidence</th><th className="px-5 py-3 text-right">Time</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {recentAnalyses.map((analysis) => (
              <tr key={analysis.fileName} className="text-[11px] text-slate-600 transition hover:bg-slate-50/70">
                <td className="px-5 py-3.5"><span className="flex items-center gap-2.5 font-semibold text-slate-700"><ImageIcon size={14} className="text-slate-400" /> {analysis.fileName}</span></td>
                <td className="px-4 py-3.5"><span className={`inline-flex rounded-md px-2 py-1 font-mono text-[8px] font-bold ring-1 ring-inset ${verdictStyles[analysis.verdict]}`}>{analysis.verdict}</span></td>
                <td className="px-4 py-3.5 text-right font-mono font-semibold text-slate-700">{analysis.confidence}</td>
                <td className="px-5 py-3.5 text-right text-slate-400">{analysis.time}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
