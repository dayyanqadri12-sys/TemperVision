import { BarChart3 } from 'lucide-react'

export default function DetectionTrends() {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
      <div>
        <p className="dashboard-kicker">Detection trends · 7 days</p>
        <h2 className="mt-1 text-base font-bold tracking-[-0.02em] text-slate-900">Image verdict activity</h2>
      </div>
      <div className="mt-6 flex min-h-[180px] flex-col items-center justify-center rounded-lg bg-slate-50 px-6 text-center">
        <span className="grid h-11 w-11 place-items-center rounded-xl bg-white text-slate-400 shadow-sm"><BarChart3 size={20} /></span>
        <p className="mt-4 text-sm font-bold text-slate-700">No detection activity yet</p>
        <p className="mt-1 max-w-md text-xs leading-5 text-slate-500">Authentic and manipulated image trends will appear here after real analyses are available.</p>
      </div>
    </section>
  )
}
