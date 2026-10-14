import { ArrowRight, CircleCheckBig } from 'lucide-react'

export default function RegistrationSuccess({ profile, onSignIn }) {
  return (
    <div className="px-6 py-10 text-center sm:px-10 sm:py-12">
      <div className="mx-auto grid h-16 w-16 place-items-center rounded-2xl border border-emerald-400/20 bg-emerald-400/10 text-emerald-400">
        <CircleCheckBig size={32} />
      </div>
      <p className="mt-6 font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-emerald-400">
        All checks passed
      </p>
      <h2 className="mt-2 text-3xl font-bold tracking-[-0.04em] text-white">Details verified</h2>
      <p className="mx-auto mt-3 max-w-sm text-sm leading-6 text-slate-400">
        Your investigator account has been created securely. Continue to sign in with the credentials you just registered.
      </p>

      <div className="my-8 rounded-xl border border-white/8 bg-white/[0.03] p-4 text-left">
        <p className="font-mono text-[8px] uppercase tracking-[0.18em] text-slate-600">Verified profile</p>
        <p className="mt-2 text-sm font-semibold text-white">{profile.full_name}</p>
        <p className="mt-1 text-xs text-slate-500">{profile.email}</p>
      </div>

      <button
        type="button"
        onClick={onSignIn}
        className="flex h-12 w-full items-center justify-center gap-3 rounded-lg bg-blue-600 px-5 font-mono text-[10px] font-bold uppercase tracking-[0.14em] text-white transition-colors hover:bg-blue-500"
      >
        Continue to sign in <ArrowRight size={15} />
      </button>
    </div>
  )
}
