export const weeklyDetections = [
  { day: 'Mon', authentic: 76, manipulated: 28 },
  { day: 'Tue', authentic: 65, manipulated: 41 },
  { day: 'Wed', authentic: 85, manipulated: 20 },
  { day: 'Thu', authentic: 57, manipulated: 48 },
  { day: 'Fri', authentic: 69, manipulated: 34 },
  { day: 'Sat', authentic: 81, manipulated: 25 },
  { day: 'Sun', authentic: 45, manipulated: 21 },
]

export const recentAnalyses = [
  { fileName: 'IMG_8821.jpg', verdict: 'Manipulated', confidence: '98.2%', time: '2m ago' },
  { fileName: 'doc_scan_v2.png', verdict: 'Authentic', confidence: '99.1%', time: '14m ago' },
  { fileName: 'screenshot_WA.jpg', verdict: 'Manipulated', confidence: '87.5%', time: '1h ago' },
  { fileName: 'passport_front.jpeg', verdict: 'Inconclusive', confidence: '54.0%', time: '2h ago' },
]

export const forgeryBreakdown = [
  { label: 'Splicing', value: 42 },
  { label: 'Inpainting', value: 28 },
  { label: 'Copy-Move', value: 18 },
  { label: 'Deepfake / GAN', value: 12 },
]
