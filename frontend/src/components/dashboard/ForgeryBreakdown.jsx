import { forgeryBreakdown } from '../../data/dashboardData.js'

export default function ForgeryBreakdown() {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <p className="dashboard-kicker">Forgery breakdown</p>
      <div className="mt-5 space-y-4">
        {forgeryBreakdown.map((item) => (
          <div key={item.label}>
            <div className="mb-1.5 flex items-center justify-between font-mono text-[8px] font-semibold text-slate-500"><span>{item.label}</span><span>{item.value}%</span></div>
            <div className="h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-blue-600" style={{ width: `${item.value}%` }} /></div>
          </div>
        ))}
      </div>
    </section>
  )
}
