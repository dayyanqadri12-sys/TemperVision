import { Cpu } from 'lucide-react'
import EmptyState from '../components/dashboard/EmptyState.jsx'
import PageHeader from '../components/dashboard/PageHeader.jsx'

export default function ProcessingPage() {
  return (
    <>
      <PageHeader eyebrow="Processing queue" title="Active image analyses" description="This page will track analyses after the processing pipeline is implemented." />
      <EmptyState
        icon={Cpu}
        title="No analyses are processing"
        description="There are no queued or active jobs. You can prepare an image now, but processing remains disabled until the next project phase."
        actionLabel="Choose an image"
        actionTo="/upload"
        note="Processing engine not implemented"
      />
    </>
  )
}
