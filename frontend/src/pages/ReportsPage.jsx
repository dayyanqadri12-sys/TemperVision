import { Files } from 'lucide-react'
import EmptyState from '../components/dashboard/EmptyState.jsx'
import PageHeader from '../components/dashboard/PageHeader.jsx'

export default function ReportsPage() {
  return (
    <>
      <PageHeader eyebrow="Evidence documentation" title="Forensic reports" description="Generated case reports will be listed here after reporting is implemented." />
      <EmptyState
        icon={Files}
        title="No reports generated"
        description="A report will require a completed analysis. Report generation and export are intentionally disabled for now."
        actionLabel="View result library"
        actionTo="/results"
        note="Report generation not implemented"
      />
    </>
  )
}
