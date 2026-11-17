import { Link } from 'react-router-dom'

export default function EmptyState({ icon: Icon, title, description, actionLabel, actionTo, note }) {
  return (
    <section className="grid min-h-[320px] place-items-center rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
      <div className="max-w-md">
        <span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-blue-50 text-blue-600">
          <Icon size={24} strokeWidth={1.8} />
        </span>
        <h3 className="mt-5 text-base font-bold text-slate-900">{title}</h3>
        <p className="mt-2 text-sm leading-6 text-slate-500">{description}</p>
        {actionLabel && actionTo && (
          <Link to={actionTo} className="mt-5 inline-flex h-10 items-center justify-center rounded-lg bg-blue-600 px-5 text-[11px] font-bold text-white transition hover:bg-blue-700">
            {actionLabel}
          </Link>
        )}
        {note && <p className="mt-4 font-mono text-[9px] uppercase tracking-[0.1em] text-slate-400">{note}</p>}
      </div>
    </section>
  )
}
