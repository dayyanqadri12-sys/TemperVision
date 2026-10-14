export default function MetricCard({ label, value, icon: Icon, tone = 'blue', detail, progress }) {
  const toneClasses = tone === 'red' ? 'text-red-600 bg-red-50' : 'text-blue-700 bg-blue-50'

  return (
    <article className="min-h-[120px] rounded-xl border border-slate-200 bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.02)]">
      <div className="flex items-center justify-between gap-3">
        <p className="font-mono text-[9px] font-bold uppercase tracking-[0.1em] text-slate-500">{label}</p>
        <span className={`grid h-7 w-7 place-items-center rounded-lg ${toneClasses}`}><Icon size={14} /></span>
      </div>
      <div className="mt-5 flex items-end justify-between gap-3">
        <p className={`text-[25px] font-extrabold tracking-[-0.04em] ${tone === 'red' ? 'text-red-600' : 'text-slate-900'}`}>{value}</p>
        {detail && <p className="pb-1 font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-slate-400">{detail}</p>}
      </div>
      {progress && (
        <div className="mt-3 h-1 rounded-full bg-slate-100"><div className="h-1 rounded-full bg-blue-600" style={{ width: progress }} /></div>
      )}
    </article>
  )
}
