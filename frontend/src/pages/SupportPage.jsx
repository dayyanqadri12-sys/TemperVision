import { BookOpenCheck, Database, Image, LifeBuoy, ShieldCheck } from 'lucide-react'
import PageHeader from '../components/dashboard/PageHeader.jsx'

const helpTopics = [
  { icon: ShieldCheck, title: 'Account access', text: 'Register locally, sign in with the same credentials, and use logout when you finish.' },
  { icon: Image, title: 'Image preparation', text: 'The Upload page currently validates and previews JPG, PNG, and WEBP images without sending them anywhere.' },
  { icon: Database, title: 'Local storage', text: 'User accounts are stored in backend/tampervision.db on this computer.' },
  { icon: BookOpenCheck, title: 'Analysis phase', text: 'Processing, detection, heatmaps, and reports will be implemented and explained in a later phase.' },
]

export default function SupportPage() {
  return (
    <>
      <PageHeader eyebrow="Help centre" title="Support and project guidance" description="A quick reference for using the current non-AI foundation." />
      <div className="grid gap-4 md:grid-cols-2">
        {helpTopics.map(({ icon: Icon, title, text }) => (
          <article key={title} className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
            <span className="grid h-10 w-10 place-items-center rounded-lg bg-blue-50 text-blue-600"><Icon size={18} /></span>
            <h3 className="mt-4 text-sm font-bold text-slate-900">{title}</h3>
            <p className="mt-2 text-xs leading-6 text-slate-500">{text}</p>
          </article>
        ))}
      </div>
      <section className="mt-5 flex flex-wrap items-center gap-4 rounded-xl border border-blue-100 bg-blue-50 p-5 sm:p-6">
        <LifeBuoy size={22} className="text-blue-600" />
        <div><p className="text-sm font-bold text-blue-900">TamperVision FYP foundation</p><p className="mt-1 text-xs text-blue-700">Current scope: local authentication, protected navigation, image preview, and honest empty states.</p></div>
      </section>
    </>
  )
}
