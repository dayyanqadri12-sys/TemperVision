import { Cpu, FileCheck2, Files, Flame, LayoutDashboard, Upload } from 'lucide-react'

export const primaryNavigation = [
  { label: 'Dashboard', icon: LayoutDashboard, to: '/dashboard' },
  { label: 'Upload', icon: Upload, to: '/upload' },
  { label: 'Processing', icon: Cpu, to: '/processing' },
  { label: 'Results', icon: FileCheck2, to: '/results' },
  { label: 'Heatmap', icon: Flame, to: '/heatmap' },
  { label: 'Reports', icon: Files, to: '/reports' },
]
