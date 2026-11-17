import { Database, KeyRound, MonitorCog, UserRound } from 'lucide-react'
import { useOutletContext } from 'react-router-dom'
import PageHeader from '../components/dashboard/PageHeader.jsx'

export default function SettingsPage() {
  const { user } = useOutletContext()

  return (
    <>
      <PageHeader eyebrow="Workspace configuration" title="Settings" description="Review the account and local-development configuration currently used by TamperVision." />
      <div className="grid gap-5 xl:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-lg bg-blue-50 text-blue-600"><UserRound size={18} /></span>
            <div><p className="text-sm font-bold text-slate-900">Account details</p><p className="mt-1 text-xs text-slate-500">Information stored in the local users table.</p></div>
          </div>
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <label className="text-[10px] font-bold uppercase tracking-[0.08em] text-slate-500">Full name<input readOnly value={user.full_name} className="mt-2 h-10 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs font-medium normal-case tracking-normal text-slate-700 outline-none" /></label>
            <label className="text-[10px] font-bold uppercase tracking-[0.08em] text-slate-500">Role<input readOnly value={user.role.replaceAll('-', ' ')} className="mt-2 h-10 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs font-medium capitalize normal-case tracking-normal text-slate-700 outline-none" /></label>
            <label className="text-[10px] font-bold uppercase tracking-[0.08em] text-slate-500 sm:col-span-2">Email<input readOnly value={user.email} className="mt-2 h-10 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs font-medium normal-case tracking-normal text-slate-700 outline-none" /></label>
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-lg bg-emerald-50 text-emerald-600"><Database size={18} /></span>
            <div><p className="text-sm font-bold text-slate-900">Local data mode</p><p className="mt-1 text-xs text-slate-500">No external database is required.</p></div>
          </div>
          <dl className="mt-6 divide-y divide-slate-100 text-xs">
            <div className="flex items-center justify-between gap-4 py-3"><dt className="text-slate-500">Database engine</dt><dd className="font-bold text-slate-800">SQLite</dd></div>
            <div className="flex items-center justify-between gap-4 py-3"><dt className="text-slate-500">Storage location</dt><dd className="font-mono text-[10px] font-semibold text-slate-700">backend/tampervision.db</dd></div>
            <div className="flex items-center justify-between gap-4 py-3"><dt className="text-slate-500">Authentication</dt><dd className="font-bold text-slate-800">Local JWT</dd></div>
          </dl>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6 xl:col-span-2">
          <div className="grid gap-5 md:grid-cols-2">
            <div className="flex gap-3"><MonitorCog size={19} className="mt-0.5 shrink-0 text-slate-400" /><div><p className="text-sm font-bold text-slate-800">Interface preferences</p><p className="mt-1 text-xs leading-5 text-slate-500">Theme and display controls can be added later without affecting analysis work.</p></div></div>
            <div className="flex gap-3"><KeyRound size={19} className="mt-0.5 shrink-0 text-slate-400" /><div><p className="text-sm font-bold text-slate-800">Password changes</p><p className="mt-1 text-xs leading-5 text-slate-500">Password update functionality is not part of the current authentication foundation.</p></div></div>
          </div>
        </section>
      </div>
    </>
  )
}
