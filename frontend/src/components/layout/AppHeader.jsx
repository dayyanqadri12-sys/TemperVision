import { ShieldCheck } from 'lucide-react'

function BrandMark() {
  return (
    <span className="relative grid h-9 w-9 place-items-center rounded-xl bg-blue-600 text-white shadow-[0_8px_24px_rgba(37,99,235,0.28)]">
      <ShieldCheck size={20} strokeWidth={2.2} />
      <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-cyan-400" />
    </span>
  )
}

export default function AppHeader({ page, onNavigate }) {
  const isRegister = page === 'register'

  return (
    <header className="relative z-20 border-b border-slate-200/90 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-[72px] max-w-[1440px] items-center justify-between px-5 sm:px-8 lg:px-12">
        <button type="button" onClick={() => onNavigate('/')} className="flex items-center gap-3 text-left">
          <BrandMark />
          <span>
            <span className="block text-[17px] font-extrabold tracking-[-0.035em]">TamperVision</span>
            <span className="hidden font-mono text-[9px] uppercase tracking-[0.24em] text-slate-400 sm:block">
              Digital Forensics Lab
            </span>
          </span>
        </button>

        <div className="flex items-center gap-3 font-mono text-[10px] uppercase tracking-[0.16em] text-slate-500">
          <span className="hidden items-center gap-2 sm:flex">
            <span className="status-pulse h-1.5 w-1.5 rounded-full bg-emerald-500" />
            Secure portal
          </span>
          <span className="h-4 w-px bg-slate-200" />
          <button
            type="button"
            onClick={() => onNavigate(isRegister ? '/' : '/register')}
            className="font-semibold text-slate-900 transition-colors hover:text-blue-600"
          >
            {isRegister ? 'Sign in' : 'Register'}
          </button>
        </div>
      </div>
    </header>
  )
}
