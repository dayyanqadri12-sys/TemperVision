import { ArrowRight, LockKeyhole, Mail, ScanSearch } from 'lucide-react'
import { useState } from 'react'
import { loginUser } from '../../services/authApi.js'

export default function LoginForm({ onRegister, onAuthenticated }) {
  const [values, setValues] = useState({ email: '', password: '' })
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setSubmitting(true)

    try {
      const auth = await loginUser({ email: values.email.trim(), password: values.password })
      onAuthenticated(auth)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="px-6 py-8 sm:px-8 sm:py-9">
      <div className="mb-8 flex items-start justify-between gap-4">
        <div>
          <p className="mb-2 font-mono text-[9px] font-semibold uppercase tracking-[0.19em] text-blue-400">
            Investigator access
          </p>
          <h2 className="text-2xl font-bold tracking-[-0.035em] text-white">Welcome back</h2>
          <p className="mt-2 text-sm leading-6 text-slate-400">
            Sign in to continue to your forensic workspace.
          </p>
        </div>
        <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl border border-white/10 bg-white/[0.04] text-blue-400">
          <ScanSearch size={21} />
        </div>
      </div>

      <div className="space-y-5">
        <label className="block">
          <span className="mb-2 flex items-center justify-between font-mono text-[9px] font-semibold uppercase tracking-[0.17em] text-slate-400">
            Professional email <span className="text-slate-600">Required</span>
          </span>
          <span className="group flex h-12 items-center gap-3 rounded-lg border border-white/10 bg-white/[0.035] px-4 transition-colors focus-within:border-blue-500/80 focus-within:bg-white/[0.055]">
            <Mail size={17} className="text-slate-500 transition-colors group-focus-within:text-blue-400" />
            <input
              type="email"
              name="email"
              autoComplete="email"
              placeholder="investigator@agency.gov"
              value={values.email}
              onChange={(event) => setValues((current) => ({ ...current, email: event.target.value }))}
              required
              className="h-full min-w-0 flex-1 border-0 bg-transparent text-sm text-white outline-none placeholder:text-slate-600"
            />
          </span>
        </label>

        <label className="block">
          <span className="mb-2 flex items-center justify-between font-mono text-[9px] font-semibold uppercase tracking-[0.17em] text-slate-400">
            Password <span className="text-slate-600">Encrypted</span>
          </span>
          <span className="group flex h-12 items-center gap-3 rounded-lg border border-white/10 bg-white/[0.035] px-4 transition-colors focus-within:border-blue-500/80 focus-within:bg-white/[0.055]">
            <LockKeyhole size={17} className="text-slate-500 transition-colors group-focus-within:text-blue-400" />
            <input
              type="password"
              name="password"
              autoComplete="current-password"
              placeholder="Enter your secure password"
              value={values.password}
              onChange={(event) => setValues((current) => ({ ...current, password: event.target.value }))}
              required
              className="h-full min-w-0 flex-1 border-0 bg-transparent text-sm text-white outline-none placeholder:text-slate-600"
            />
          </span>
        </label>

        <div className="flex items-center justify-between gap-4 pt-1 font-mono text-[10px] text-slate-500">
          <label className="flex items-center gap-2.5">
            <input type="checkbox" className="h-3.5 w-3.5 accent-blue-600" />
            Remember device
          </label>
          <span className="text-blue-400">Forgot password?</span>
        </div>

        {error && (
          <p role="alert" className="rounded-lg border border-red-400/20 bg-red-400/10 px-4 py-3 text-xs leading-5 text-red-300">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="flex h-12 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 font-mono text-[9px] font-bold uppercase tracking-[0.1em] text-white shadow-[0_12px_30px_rgba(37,99,235,0.26)] transition-colors hover:bg-blue-500 disabled:cursor-wait disabled:opacity-60 sm:gap-3 sm:px-5 sm:text-[10px] sm:tracking-[0.17em]"
        >
          {submitting ? 'Checking credentials…' : 'Sign in'} {!submitting && <ArrowRight size={15} />}
        </button>

        <div className="flex items-center gap-3 py-1">
          <span className="h-px flex-1 bg-white/8" />
          <span className="font-mono text-[8px] uppercase tracking-[0.18em] text-slate-600">or continue with</span>
          <span className="h-px flex-1 bg-white/8" />
        </div>

        <button
          type="button"
          className="flex h-12 w-full items-center justify-center gap-3 rounded-lg border border-white/10 bg-white/[0.02] text-xs font-semibold text-slate-300 transition-colors hover:bg-white/[0.05]"
        >
          <span className="google-mark text-base font-bold">G</span>
          Continue with Google
        </button>
      </div>

      <p className="mt-7 text-center text-[11px] leading-5 text-slate-600">
        New to TamperVision?{' '}
        <button type="button" onClick={onRegister} className="font-semibold text-blue-400 hover:text-blue-300">
          Create an investigator account
        </button>
      </p>
    </form>
  )
}
