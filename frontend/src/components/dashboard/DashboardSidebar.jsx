import {
  LifeBuoy,
  LogOut,
  Plus,
  Settings,
  ShieldCheck,
} from 'lucide-react'
import { Link, NavLink } from 'react-router-dom'
import { primaryNavigation } from './dashboardNavigation.js'

const secondaryNavigation = [
  { label: 'Settings', icon: Settings, to: '/settings' },
  { label: 'Support', icon: LifeBuoy, to: '/support' },
]

const navClasses = ({ isActive }) =>
  `flex h-10 w-full items-center gap-3 rounded-lg px-3 text-left text-[12px] font-semibold transition ${
    isActive ? 'bg-blue-50 text-blue-700' : 'text-slate-500 hover:bg-slate-50 hover:text-slate-800'
  }`

export default function DashboardSidebar({ user, onLogout }) {
  const initials = user.full_name
    .split(' ')
    .slice(0, 2)
    .map((name) => name[0])
    .join('')

  return (
    <aside className="hidden min-h-screen w-[228px] shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
      <Link to="/dashboard" className="flex h-[76px] items-center gap-3 border-b border-slate-100 px-6">
        <span className="grid h-10 w-10 place-items-center rounded-xl bg-blue-600 text-white shadow-[0_8px_20px_rgba(37,99,235,0.22)]">
          <ShieldCheck size={21} />
        </span>
        <div>
          <p className="text-[15px] font-extrabold tracking-[-0.025em] text-slate-900">TamperVision</p>
          <p className="mt-0.5 font-mono text-[7px] font-semibold uppercase tracking-[0.18em] text-slate-400">Image forensics workspace</p>
        </div>
      </Link>

      <div className="px-4 pt-5">
        <Link to="/upload" className="flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 text-[11px] font-bold text-white shadow-sm transition hover:bg-blue-700">
          <Plus size={15} /> New analysis
        </Link>
      </div>

      <nav aria-label="Dashboard navigation" className="mt-5 space-y-1 px-3">
        {primaryNavigation.map(({ label, icon: Icon, to }) => (
          <NavLink key={label} to={to} className={navClasses}>
            {({ isActive }) => (
              <>
                <Icon size={16} strokeWidth={isActive ? 2.4 : 1.8} /> {label}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="mt-auto border-t border-slate-100 p-3">
        {secondaryNavigation.map(({ label, icon: Icon, to }) => (
          <NavLink key={label} to={to} className={navClasses}>
            <Icon size={15} /> {label}
          </NavLink>
        ))}
        <div className="mt-3 flex items-center gap-2 rounded-xl bg-slate-50 p-3">
          <Link to="/profile" className="flex min-w-0 flex-1 items-center gap-3 rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-900 text-[10px] font-bold text-white">{initials}</span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[11px] font-bold text-slate-800">{user.full_name}</span>
              <span className="mt-0.5 block truncate font-mono text-[8px] uppercase tracking-[0.08em] text-slate-400">{user.role.replaceAll('-', ' ')}</span>
            </span>
          </Link>
          <button type="button" onClick={onLogout} aria-label="Sign out" title="Sign out" className="rounded-md p-1.5 text-slate-400 transition hover:bg-white hover:text-red-500">
            <LogOut size={15} />
          </button>
        </div>
      </div>
    </aside>
  )
}
