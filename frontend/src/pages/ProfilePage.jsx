import { LogOut, Mail, ShieldCheck, UserRound } from 'lucide-react'
import { Link, useOutletContext } from 'react-router-dom'
import PageHeader from '../components/dashboard/PageHeader.jsx'

export default function ProfilePage() {
  const { user, onLogout } = useOutletContext()
  const initials = user.full_name.split(' ').slice(0, 2).map((name) => name[0]).join('')

  return (
    <>
      <PageHeader eyebrow="Investigator account" title="Profile" description="Your authenticated local TamperVision identity." />
      <section className="mx-auto max-w-3xl overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="h-28 bg-gradient-to-r from-blue-700 to-blue-500" />
        <div className="px-6 pb-7 sm:px-8">
          <span className="-mt-10 grid h-20 w-20 place-items-center rounded-2xl border-4 border-white bg-slate-900 text-xl font-extrabold text-white shadow-lg">{initials}</span>
          <div className="mt-5 flex flex-wrap items-start justify-between gap-4">
            <div><h3 className="text-xl font-extrabold tracking-[-0.025em] text-slate-900">{user.full_name}</h3><p className="mt-1 text-xs capitalize text-slate-500">{user.role.replaceAll('-', ' ')}</p></div>
            <div className="flex gap-2">
              <Link to="/settings" className="inline-flex h-9 items-center rounded-lg border border-slate-200 px-4 text-[10px] font-bold text-slate-600 hover:bg-slate-50">Settings</Link>
              <button type="button" onClick={onLogout} className="inline-flex h-9 items-center gap-2 rounded-lg bg-red-50 px-4 text-[10px] font-bold text-red-600 hover:bg-red-100"><LogOut size={14} /> Sign out</button>
            </div>
          </div>
          <div className="mt-7 grid gap-4 border-t border-slate-100 pt-6 sm:grid-cols-2">
            <div className="flex items-center gap-3 rounded-lg bg-slate-50 p-4"><Mail size={17} className="text-slate-400" /><div><p className="text-[9px] font-bold uppercase tracking-[0.08em] text-slate-400">Email</p><p className="mt-1 text-xs font-semibold text-slate-700">{user.email}</p></div></div>
            <div className="flex items-center gap-3 rounded-lg bg-slate-50 p-4"><ShieldCheck size={17} className="text-slate-400" /><div><p className="text-[9px] font-bold uppercase tracking-[0.08em] text-slate-400">Account ID</p><p className="mt-1 text-xs font-semibold text-slate-700">Investigator #{user.id}</p></div></div>
          </div>
          <div className="mt-5 flex items-start gap-3 rounded-lg border border-slate-200 p-4"><UserRound size={17} className="mt-0.5 shrink-0 text-blue-500" /><p className="text-xs leading-5 text-slate-500">Profile information is read from the authenticated user returned by FastAPI’s <code className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-700">/auth/me</code> endpoint.</p></div>
        </div>
      </section>
    </>
  )
}
