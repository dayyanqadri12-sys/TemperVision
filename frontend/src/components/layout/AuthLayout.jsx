import AppFooter from './AppFooter.jsx'
import AppHeader from './AppHeader.jsx'
import HeroSection from './HeroSection.jsx'

export default function AuthLayout({ page, onNavigate, children }) {
  const columnLayout = page === 'register' ? 'lg:grid-cols-[1fr_580px]' : 'lg:grid-cols-[1fr_520px]'

  return (
    <div className="min-h-screen bg-[#f8f9fc] text-slate-950">
      <AppHeader page={page} onNavigate={onNavigate} />

      <main className="forensic-grid relative isolate overflow-hidden">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_73%_44%,rgba(37,99,235,0.08),transparent_31%)]" />
        <div
          className={`relative mx-auto grid min-h-[calc(100vh-144px)] max-w-[1440px] items-center gap-14 px-5 py-14 sm:px-8 lg:px-12 lg:py-20 xl:gap-24 ${columnLayout}`}
        >
          <HeroSection page={page} />
          {children}
        </div>
      </main>

      <AppFooter />
    </div>
  )
}
