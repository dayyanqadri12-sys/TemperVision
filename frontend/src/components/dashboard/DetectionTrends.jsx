import { weeklyDetections } from '../../data/dashboardData.js'

export default function DetectionTrends() {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="dashboard-kicker">Detection trends · 7 days</p>
          <h2 className="mt-1 text-base font-bold tracking-[-0.02em] text-slate-900">Image verdict activity</h2>
        </div>
        <div className="flex items-center gap-4 font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-slate-400">
          <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-full bg-blue-100" /> Authentic</span>
          <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-full bg-blue-600" /> Manipulated</span>
        </div>
      </div>

      <div className="mt-6 flex h-[220px] gap-3">
        <div className="flex w-7 flex-col justify-between pb-7 text-right font-mono text-[8px] text-slate-400">
          <span>100</span><span>75</span><span>50</span><span>25</span><span>0</span>
        </div>
        <div className="chart-grid flex min-w-[460px] flex-1 items-end justify-around gap-4 overflow-hidden border-b border-slate-200 px-2 pb-7">
          {weeklyDetections.map((item) => (
            <div key={item.day} className="relative flex h-full flex-1 items-end justify-center gap-2">
              <div className="w-3 rounded-t bg-blue-100 sm:w-4" style={{ height: `${item.authentic}%` }} title={`${item.authentic} authentic`} />
              <div className="w-3 rounded-t bg-blue-600 sm:w-4" style={{ height: `${item.manipulated}%` }} title={`${item.manipulated} manipulated`} />
              <span className="absolute -bottom-5 font-mono text-[8px] font-semibold text-slate-500">{item.day}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
