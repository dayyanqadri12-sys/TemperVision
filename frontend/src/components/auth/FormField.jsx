const fieldFrame =
  'group flex h-12 items-center gap-3 rounded-lg border bg-white/[0.035] px-4 transition-colors focus-within:border-blue-500/80 focus-within:bg-white/[0.055]'

export function FieldError({ id, message }) {
  if (!message) return null
  return <p id={id} className="mt-1.5 text-[11px] text-rose-400">{message}</p>
}

export function TextField({
  label,
  icon: Icon,
  name,
  type = 'text',
  value,
  onChange,
  placeholder,
  autoComplete,
  error,
  describedBy,
  showError = true,
}) {
  const errorId = `${name}-error`

  return (
    <label className="block">
      <span className="mb-2 block font-mono text-[9px] font-semibold uppercase tracking-[0.17em] text-slate-400">
        {label}
      </span>
      <span className={`${fieldFrame} ${error ? 'border-rose-500/60' : 'border-white/10'}`}>
        <Icon size={17} className="shrink-0 text-slate-500" />
        <input
          type={type}
          name={name}
          autoComplete={autoComplete}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? errorId : describedBy}
          className="h-full min-w-0 flex-1 border-0 bg-transparent text-sm text-white outline-none placeholder:text-slate-600"
        />
      </span>
      {showError && <FieldError id={errorId} message={error} />}
    </label>
  )
}

export function SelectField({ label, icon: Icon, name, value, onChange, options, error }) {
  const errorId = `${name}-error`

  return (
    <label className="block">
      <span className="mb-2 block font-mono text-[9px] font-semibold uppercase tracking-[0.17em] text-slate-400">
        {label}
      </span>
      <span className={`${fieldFrame} ${error ? 'border-rose-500/60' : 'border-white/10'}`}>
        <Icon size={17} className="shrink-0 text-slate-500" />
        <select
          name={name}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? errorId : undefined}
          className="auth-select h-full min-w-0 flex-1 border-0 bg-transparent text-sm text-white outline-none"
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>{option.label}</option>
          ))}
        </select>
      </span>
      <FieldError id={errorId} message={error} />
    </label>
  )
}
