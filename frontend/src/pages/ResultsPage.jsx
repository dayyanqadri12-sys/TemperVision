import { FileSearch } from 'lucide-react'
import EmptyState from '../components/dashboard/EmptyState.jsx'
import PageHeader from '../components/dashboard/PageHeader.jsx'

export default function ResultsPage() {
  return (
    <>
      <PageHeader eyebrow="Case library" title="Analysis results" description="Completed forensic checks and their verdicts will be stored here." />
      <EmptyState
        icon={FileSearch}
        title="No analysis results yet"
        description="This is an honest empty state. Results will appear only after a real image-processing workflow creates them."
        actionLabel="Prepare a new analysis"
        actionTo="/upload"
        note="No sample or hard-coded results"
      />
    </>
  )
}
