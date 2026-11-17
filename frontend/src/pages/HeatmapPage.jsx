import { Flame } from 'lucide-react'
import EmptyState from '../components/dashboard/EmptyState.jsx'
import PageHeader from '../components/dashboard/PageHeader.jsx'

export default function HeatmapPage() {
  return (
    <>
      <PageHeader eyebrow="Visual evidence" title="Forensic heatmaps" description="Heatmaps will highlight suspicious image regions after an analysis result exists." />
      <EmptyState
        icon={Flame}
        title="No heatmap available"
        description="Heatmap generation depends on the future analysis pipeline. Nothing has been generated or simulated."
        actionLabel="Go to image preparation"
        actionTo="/upload"
        note="Heatmap generation not implemented"
      />
    </>
  )
}
