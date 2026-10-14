import { FileText, Flame, History, Upload } from 'lucide-react'

const actions = [
  { label: 'Upload', icon: Upload },
  { label: 'Heatmap', icon: Flame },
  { label: 'Report', icon: FileText },
  { label: 'History', icon: History },
]

export default function QuickActions() {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <p className="dashboard-kicker">Quick actions</p>
      <div className="mt-4 grid grid-cols-2 gap-2.5">
        {actions.map(({ label, icon: Icon }) => (
          <button key={label} type="button" className="flex h-20 flex-col items-center justify-center gap-2 rounded-lg border border-slate-200 text-[9px] font-bold text-slate-600 transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-700">
            <Icon size={18} strokeWidth={1.8} /> {label}
          </button>
        ))}
      </div>
    </section>
  )
}
