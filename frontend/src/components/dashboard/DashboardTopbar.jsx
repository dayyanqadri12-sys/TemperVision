import { useState } from 'react'
import { Bell, Download, FileText, Search, ShieldCheck, UserRound } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function DashboardTopbar({ user, pageTitle }) {
  const [showNotifications, setShowNotifications] = useState(false)

  return (
    <header className="sticky top-0 z-20 flex min-h-[76px] items-center gap-4 border-b border-slate-200 bg-white/95 px-5 backdrop-blur sm:px-7 xl:px-9">
      <div className="flex min-w-0 items-center gap-3">
        <Link to="/dashboard" className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-blue-600 text-white lg:hidden" aria-label="Dashboard">
          <ShieldCheck size={19} />
        </Link>
        <div>
          <h1 className="text-xl font-extrabold leading-5 tracking-[-0.035em] text-blue-800 sm:text-2xl">{pageTitle}</h1>
          <p className="mt-1 text-[10px] font-medium text-slate-400 sm:hidden">TamperVision workspace</p>
        </div>
      </div>

      <nav className="ml-5 hidden items-center gap-9 xl:flex">
        <Link to="/results" className="text-center text-[10px] font-semibold leading-4 text-slate-500 hover:text-blue-700">Case<br />Library</Link>
        <button type="button" disabled title="Available after analysis data exists" className="cursor-not-allowed text-center text-[10px] font-semibold leading-4 text-slate-300">Team<br />Analytics</button>
      </nav>

      <div className="relative ml-auto flex items-center gap-2 sm:gap-3">
        <label title="Search will be enabled when analysis records exist" className="hidden h-9 w-56 cursor-not-allowed items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 text-slate-300 md:flex xl:w-64">
          <Search size={14} />
          <input disabled className="min-w-0 flex-1 cursor-not-allowed bg-transparent text-[10px] outline-none placeholder:text-slate-300" placeholder="No analysis records to search" />
        </label>
        <button type="button" disabled title="No reports are available to export" className="hidden h-9 cursor-not-allowed items-center gap-2 rounded-lg border border-slate-200 px-4 text-[10px] font-bold text-slate-300 sm:flex">
          <Download size={14} /> Export
        </button>
        <button type="button" disabled title="Report generation will be enabled after analysis is implemented" className="hidden h-9 cursor-not-allowed items-center gap-2 rounded-lg bg-slate-200 px-4 text-[10px] font-bold text-slate-400 sm:flex">
          <FileText size={14} /> Generate report
        </button>
        <span className="mx-1 hidden h-7 w-px bg-slate-200 sm:block" />
        <button
          type="button"
          aria-label="Notifications"
          aria-expanded={showNotifications}
          onClick={() => setShowNotifications((value) => !value)}
          className="grid h-9 w-9 place-items-center rounded-lg text-slate-500 hover:bg-slate-50"
        >
          <Bell size={17} />
        </button>
        <Link to="/profile" aria-label={`${user.full_name} profile`} className="grid h-9 w-9 place-items-center rounded-lg border border-slate-200 text-slate-500 hover:bg-slate-50">
          <UserRound size={17} />
        </Link>

        {showNotifications && (
          <div className="absolute right-10 top-12 w-64 rounded-xl border border-slate-200 bg-white p-4 shadow-xl">
            <p className="text-[11px] font-bold text-slate-800">Notifications</p>
            <p className="mt-2 text-[10px] leading-5 text-slate-500">No notifications yet. Processing updates will appear here in a later phase.</p>
          </div>
        )}
      </div>
    </header>
  )
}
