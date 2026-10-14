import {
  Cpu,
  FileCheck2,
  Files,
  Flame,
  LayoutDashboard,
  LifeBuoy,
  LogOut,
  Plus,
  Settings,
  ShieldCheck,
  Upload,
} from 'lucide-react'

const primaryNavigation = [
  { label: 'Dashboard', icon: LayoutDashboard, active: true },
  { label: 'Upload', icon: Upload },
  { label: 'Processing', icon: Cpu },
  { label: 'Results', icon: FileCheck2 },
  { label: 'Heatmap', icon: Flame },
  { label: 'Reports', icon: Files },
]

export default function DashboardSidebar({ user, onLogout }) {
  const initials = user.full_name
    .split(' ')
    .slice(0, 2)
    .map((name) => name[0])
    .join('')

  return (
    <aside className="hidden min-h-screen w-[228px] shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
      <div className="flex h-[76px] items-center gap-3 border-b border-slate-100 px-6">
        <span className="grid h-10 w-10 place-items-center rounded-xl bg-blue-600 text-white shadow-[0_8px_20px_rgba(37,99,235,0.22)]">
          <ShieldCheck size={21} />
        </span>
        <div>
          <p className="text-[15px] font-extrabold tracking-[-0.025em] text-slate-900">TamperVision</p>
          <p className="mt-0.5 font-mono text-[7px] font-semibold uppercase tracking-[0.18em] text-slate-400">AI image forensics</p>
        </div>
      </div>

      <div className="px-4 pt-5">
        <button type="button" className="flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 text-[11px] font-bold text-white shadow-sm transition hover:bg-blue-700">
          <Plus size={15} /> New analysis
        </button>
      </div>

      <nav aria-label="Dashboard navigation" className="mt-5 space-y-1 px-3">
        {primaryNavigation.map(({ label, icon: Icon, active }) => (
          <button
            key={label}
            type="button"
            className={`flex h-10 w-full items-center gap-3 rounded-lg px-3 text-left text-[12px] font-semibold transition ${
              active ? 'bg-blue-50 text-blue-700' : 'text-slate-500 hover:bg-slate-50 hover:text-slate-800'
            }`}
          >
            <Icon size={16} strokeWidth={active ? 2.4 : 1.8} /> {label}
          </button>
        ))}
      </nav>

      <div className="mt-auto border-t border-slate-100 p-3">
        <button type="button" className="flex h-9 w-full items-center gap-3 rounded-lg px-3 text-[11px] font-semibold text-slate-500 hover:bg-slate-50">
          <Settings size={15} /> Settings
        </button>
        <button type="button" className="flex h-9 w-full items-center gap-3 rounded-lg px-3 text-[11px] font-semibold text-slate-500 hover:bg-slate-50">
          <LifeBuoy size={15} /> Support
        </button>
        <div className="mt-3 flex items-center gap-3 rounded-xl bg-slate-50 p-3">
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-900 text-[10px] font-bold text-white">{initials}</span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-[11px] font-bold text-slate-800">{user.full_name}</p>
            <p className="mt-0.5 truncate font-mono text-[8px] uppercase tracking-[0.08em] text-slate-400">{user.role.replaceAll('-', ' ')}</p>
          </div>
          <button type="button" onClick={onLogout} aria-label="Sign out" title="Sign out" className="text-slate-400 transition hover:text-red-500">
            <LogOut size={15} />
          </button>
        </div>
      </div>
    </aside>
  )
}
