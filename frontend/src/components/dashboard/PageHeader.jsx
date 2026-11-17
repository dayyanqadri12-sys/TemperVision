export default function PageHeader({ eyebrow, title, description, children }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl">
        <p className="dashboard-kicker">{eyebrow}</p>
        <h2 className="mt-2 text-2xl font-extrabold tracking-[-0.035em] text-slate-900">{title}</h2>
        {description && <p className="mt-2 text-sm leading-6 text-slate-500">{description}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </header>
  )
}
