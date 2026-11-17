import { ScanLine } from 'lucide-react'

export default function ForgeryBreakdown() {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <p className="dashboard-kicker">Forgery breakdown</p>
      <div className="mt-5 rounded-lg bg-slate-50 px-4 py-7 text-center">
        <ScanLine size={20} className="mx-auto text-slate-400" />
        <p className="mt-3 text-[11px] font-bold text-slate-700">No classification data</p>
        <p className="mt-1 text-[10px] leading-5 text-slate-500">Breakdown values will come from completed analyses.</p>
      </div>
    </section>
  )
}
