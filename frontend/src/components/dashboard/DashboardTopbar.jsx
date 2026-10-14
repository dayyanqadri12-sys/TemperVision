import { Bell, Download, FileText, Search, ShieldCheck, UserRound } from 'lucide-react'

export default function DashboardTopbar({ user }) {
  return (
    <header className="sticky top-0 z-20 flex min-h-[76px] items-center gap-4 border-b border-slate-200 bg-white/95 px-5 backdrop-blur sm:px-7 xl:px-9">
      <div className="flex min-w-0 items-center gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-blue-600 text-white lg:hidden">
          <ShieldCheck size={19} />
        </span>
        <div>
          <h1 className="text-xl font-extrabold leading-5 tracking-[-0.035em] text-blue-800 sm:text-2xl">Mission Control</h1>
          <p className="mt-1 text-[10px] font-medium text-slate-400 sm:hidden">TamperVision dashboard</p>
        </div>
      </div>

      <nav className="ml-5 hidden items-center gap-9 xl:flex">
        <button type="button" className="text-center text-[10px] font-semibold leading-4 text-slate-500 hover:text-blue-700">Case<br />Library</button>
        <button type="button" className="text-center text-[10px] font-semibold leading-4 text-slate-500 hover:text-blue-700">Team<br />Analytics</button>
      </nav>

      <div className="ml-auto flex items-center gap-2 sm:gap-3">
        <label className="hidden h-9 w-56 items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 text-slate-400 md:flex xl:w-64">
          <Search size={14} />
          <input className="min-w-0 flex-1 bg-transparent text-[10px] text-slate-700 outline-none placeholder:text-slate-400" placeholder="Search hash, case ID…" />
        </label>
        <button type="button" className="hidden h-9 items-center gap-2 rounded-lg border border-slate-200 px-4 text-[10px] font-bold text-slate-600 transition hover:bg-slate-50 sm:flex">
          <Download size={14} /> Export
        </button>
        <button type="button" className="hidden h-9 items-center gap-2 rounded-lg bg-blue-600 px-4 text-[10px] font-bold text-white transition hover:bg-blue-700 sm:flex">
          <FileText size={14} /> Generate report
        </button>
        <span className="mx-1 hidden h-7 w-px bg-slate-200 sm:block" />
        <button type="button" aria-label="Notifications" className="grid h-9 w-9 place-items-center rounded-lg text-slate-500 hover:bg-slate-50"><Bell size={17} /></button>
        <button type="button" aria-label={`${user.full_name} profile`} className="grid h-9 w-9 place-items-center rounded-lg border border-slate-200 text-slate-500 hover:bg-slate-50"><UserRound size={17} /></button>
      </div>
    </header>
  )
}
