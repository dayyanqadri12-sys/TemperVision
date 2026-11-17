import { FileText, Flame, History, Upload } from 'lucide-react'
import { Link } from 'react-router-dom'

const actions = [
  { label: 'Upload', icon: Upload, to: '/upload' },
  { label: 'Heatmap', icon: Flame, to: '/heatmap' },
  { label: 'Reports', icon: FileText, to: '/reports' },
  { label: 'History', icon: History, to: '/results' },
]

export default function QuickActions() {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <p className="dashboard-kicker">Quick actions</p>
      <div className="mt-4 grid grid-cols-2 gap-2.5">
        {actions.map(({ label, icon: Icon, to }) => (
          <Link key={label} to={to} className="flex h-20 flex-col items-center justify-center gap-2 rounded-lg border border-slate-200 text-[9px] font-bold text-slate-600 transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-700">
            <Icon size={18} strokeWidth={1.8} /> {label}
          </Link>
        ))}
      </div>
    </section>
  )
}
