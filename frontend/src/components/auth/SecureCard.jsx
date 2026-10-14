import { CircleCheck } from 'lucide-react'

export default function SecureCard({ children, status = 'Secure handshake: OK' }) {
  return (
    <section className="relative w-full lg:justify-self-end">
      <span className="corner-bracket corner-bracket-tl" aria-hidden="true" />
      <span className="corner-bracket corner-bracket-br" aria-hidden="true" />

      <div className="card-glow relative overflow-hidden rounded-2xl border border-white/10 bg-[#0d0f13] shadow-[0_32px_90px_rgba(15,23,42,0.28)]">
        <div className="scanline" aria-hidden="true" />
        <div className="flex items-center justify-between border-b border-white/8 bg-white/[0.025] px-6 py-4 font-mono text-[9px] uppercase tracking-[0.16em] text-slate-500 sm:px-8">
          <span className="flex items-center gap-2">
            <CircleCheck size={12} className="text-emerald-400" />
            {status}
          </span>
          <span>AES-256</span>
        </div>
        {children}
      </div>
    </section>
  )
}
