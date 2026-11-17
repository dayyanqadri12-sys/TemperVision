import { NavLink } from 'react-router-dom'
import { primaryNavigation } from './dashboardNavigation.js'

export default function DashboardMobileNav() {
  return (
    <nav aria-label="Mobile dashboard navigation" className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-white px-3 py-2 lg:hidden">
      {primaryNavigation.map(({ label, icon: Icon, to }) => (
        <NavLink
          key={label}
          to={to}
          className={({ isActive }) =>
            `flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-2 text-[10px] font-bold transition ${
              isActive ? 'bg-blue-50 text-blue-700' : 'text-slate-500 hover:bg-slate-50'
            }`
          }
        >
          <Icon size={14} /> {label}
        </NavLink>
      ))}
    </nav>
  )
}
