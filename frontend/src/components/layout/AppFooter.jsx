export default function AppFooter() {
  return (
    <footer className="relative z-20 border-t border-slate-200 bg-[#f4f6ff]">
      <div className="mx-auto flex min-h-[72px] max-w-[1440px] flex-col justify-center gap-3 px-5 py-5 font-mono text-[9px] uppercase tracking-[0.12em] text-slate-400 sm:flex-row sm:items-center sm:justify-between sm:px-8 lg:px-12">
        <p>© 2026 TamperVision Forensic Systems · Evidence integrity first</p>
        <div className="flex flex-wrap gap-x-5 gap-y-2">
          <span>Security policy</span>
          <span>Privacy</span>
          <span>System status</span>
        </div>
      </div>
    </footer>
  )
}
