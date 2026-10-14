import { FlaskConical, Landmark, Scale } from 'lucide-react'

const trustSignals = [
  { icon: Landmark, label: 'Institutions' },
  { icon: Scale, label: 'Investigators' },
  { icon: FlaskConical, label: 'Researchers' },
]

const heroContent = {
  login: {
    eyebrow: 'Evidence integrity platform / 01',
    title: 'See beyond',
    accent: 'the pixels.',
    description:
      'Forensic-grade image verification for journalists, researchers, and law enforcement. Inspect visual evidence with confidence.',
  },
  register: {
    eyebrow: 'Secure investigator enrollment / 02',
    title: 'Begin with',
    accent: 'verified access.',
    description:
      'Create your investigator profile with strong credentials. Every field is checked before your workspace access can continue.',
  },
}

export default function HeroSection({ page }) {
  const hero = heroContent[page]

  return (
    <section className="max-w-[650px] lg:pb-6">
      <div className="mb-7 inline-flex items-center gap-2 rounded-md border border-blue-200 bg-blue-50 px-3 py-1.5 font-mono text-[10px] font-bold uppercase tracking-[0.18em] text-blue-700 shadow-sm">
        <span className="status-pulse h-1.5 w-1.5 rounded-full bg-blue-600" />
        System online
      </div>

      <p className="mb-4 font-mono text-[11px] font-semibold uppercase tracking-[0.25em] text-slate-400">
        {hero.eyebrow}
      </p>
      <h1 className="max-w-[650px] text-[clamp(2.8rem,5.2vw,5.4rem)] font-black leading-[0.92] tracking-[-0.065em] text-slate-950">
        {hero.title}
        <span className="block text-blue-600">{hero.accent}</span>
      </h1>
      <p className="mt-7 max-w-[590px] text-[16px] leading-7 text-slate-600 sm:text-[17px]">
        {hero.description}
      </p>

      <div className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-4 border-t border-slate-200 pt-6">
        <span className="font-mono text-[9px] font-semibold uppercase tracking-[0.2em] text-slate-400">
          Built for
        </span>
        {trustSignals.map(({ icon: Icon, label }) => (
          <span key={label} className="flex items-center gap-2 text-xs font-semibold text-slate-500">
            <Icon size={17} strokeWidth={1.7} />
            <span className="hidden xl:inline">{label}</span>
          </span>
        ))}
      </div>
    </section>
  )
}
