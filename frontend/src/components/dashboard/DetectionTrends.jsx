import { BarChart3 } from 'lucide-react'

export default function DetectionTrends({ trends = [] }) {
  const maximum = Math.max(1, ...trends.flatMap((point) => [point.authentic, point.manipulated]))
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
      <div>
        <p className="dashboard-kicker">Detection trends · 7 days</p>
        <h2 className="mt-1 text-base font-bold tracking-[-0.02em] text-slate-900">Image verdict activity</h2>
      </div>
      {trends.every((point) => point.authentic === 0 && point.manipulated === 0) ? <div className="mt-6 flex min-h-[180px] flex-col items-center justify-center rounded-lg bg-slate-50 px-6 text-center">
        <span className="grid h-11 w-11 place-items-center rounded-xl bg-white text-slate-400 shadow-sm"><BarChart3 size={20} /></span>
        <p className="mt-4 text-sm font-bold text-slate-700">No detection activity yet</p>
        <p className="mt-1 max-w-md text-xs leading-5 text-slate-500">Authentic and manipulated image trends will appear here after real analyses are available.</p>
      </div> : <div className="mt-6 grid h-[220px] grid-cols-7 items-end gap-3 rounded-lg bg-slate-50 p-5">
        {trends.map((point) => <div key={point.date} className="flex h-full flex-col justify-end gap-1 text-center"><div className="flex flex-1 items-end justify-center gap-1"><span className="w-3 rounded-t bg-blue-200" style={{ height: `${Math.max(3, point.authentic / maximum * 100)}%` }} title={`Authentic ${point.authentic}`} /><span className="w-3 rounded-t bg-blue-600" style={{ height: `${Math.max(3, point.manipulated / maximum * 100)}%` }} title={`Manipulated ${point.manipulated}`} /></div><span className="font-mono text-[8px] text-slate-400">{new Date(`${point.date}T00:00:00`).toLocaleDateString(undefined, { weekday: 'short' })}</span></div>)}
      </div>}
    </section>
  )
}
