import { ScanLine } from 'lucide-react'

export default function ForgeryBreakdown({ authentic = 0, manipulated = 0 }) {
  const total = authentic + manipulated
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <p className="dashboard-kicker">Forgery breakdown</p>
      {total === 0 ? <div className="mt-5 rounded-lg bg-slate-50 px-4 py-7 text-center">
        <ScanLine size={20} className="mx-auto text-slate-400" />
        <p className="mt-3 text-[11px] font-bold text-slate-700">No classification data</p>
        <p className="mt-1 text-[10px] leading-5 text-slate-500">Breakdown values will come from completed analyses.</p>
      </div> : <div className="mt-5 space-y-4"><div><div className="flex justify-between text-[10px]"><span className="font-bold text-slate-600">Authentic</span><span>{authentic}</span></div><div className="mt-2 h-1.5 rounded-full bg-slate-100"><div className="h-1.5 rounded-full bg-emerald-500" style={{ width: `${authentic / total * 100}%` }} /></div></div><div><div className="flex justify-between text-[10px]"><span className="font-bold text-slate-600">Manipulated</span><span>{manipulated}</span></div><div className="mt-2 h-1.5 rounded-full bg-slate-100"><div className="h-1.5 rounded-full bg-red-500" style={{ width: `${manipulated / total * 100}%` }} /></div></div></div>}
    </section>
  )
}
