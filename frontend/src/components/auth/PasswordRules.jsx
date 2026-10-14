import { Check } from 'lucide-react'
import { FieldError } from './FormField.jsx'

export default function PasswordRules({ checks, error }) {
  return (
    <>
      <div id="password-rules" className="grid grid-cols-2 gap-x-3 gap-y-2 rounded-lg border border-white/8 bg-white/[0.025] p-3">
        {checks.map((check) => (
          <span key={check.label} className={`flex items-center gap-2 text-[10px] ${check.met ? 'text-emerald-400' : 'text-slate-600'}`}>
            <span className={`grid h-3.5 w-3.5 place-items-center rounded-full ${check.met ? 'bg-emerald-400/15' : 'bg-white/5'}`}>
              <Check size={9} />
            </span>
            {check.label}
          </span>
        ))}
      </div>
      <FieldError id="password-error" message={error} />
    </>
  )
}
