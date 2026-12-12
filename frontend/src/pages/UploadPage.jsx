import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { FileImage, ImagePlus, Info, LockKeyhole, Trash2, UploadCloud } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import PageHeader from '../components/dashboard/PageHeader.jsx'
import { createAnalysis } from '../services/analysisApi.js'

const allowedTypes = new Set(['image/jpeg', 'image/png', 'image/webp'])
const maximumFileSize = 10 * 1024 * 1024

function formatBytes(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function UploadPage() {
  const navigate = useNavigate()
  const inputId = useId()
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [dragging, setDragging] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const previewUrl = useMemo(() => (file ? URL.createObjectURL(file) : ''), [file])

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl)
    }
  }, [previewUrl])

  const selectFile = (selectedFile) => {
    setError('')
    if (!selectedFile) return

    if (!allowedTypes.has(selectedFile.type)) {
      setFile(null)
      setError('Choose a JPG, PNG, or WEBP image.')
      return
    }

    if (selectedFile.size > maximumFileSize) {
      setFile(null)
      setError('The selected image is larger than 10 MB.')
      return
    }

    setFile(selectedFile)
  }

  const clearFile = () => {
    setFile(null)
    setError('')
    if (inputRef.current) inputRef.current.value = ''
  }

  const startAnalysis = async () => {
    if (!file || submitting) return
    setSubmitting(true)
    setError('')
    try {
      const analysis = await createAnalysis(file)
      navigate(`/processing?id=${analysis.id}`)
    } catch (requestError) {
      setError(requestError.message)
      setSubmitting(false)
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="New analysis"
        title="Prepare an image for verification"
        description="Choose an image, verify the preview, and submit it to the TamperVision AI pipeline."
      />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-7">
          {!file ? (
            <div
              onDragEnter={(event) => { event.preventDefault(); setDragging(true) }}
              onDragOver={(event) => event.preventDefault()}
              onDragLeave={(event) => { event.preventDefault(); setDragging(false) }}
              onDrop={(event) => {
                event.preventDefault()
                setDragging(false)
                selectFile(event.dataTransfer.files[0])
              }}
              className={`grid min-h-[380px] place-items-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition ${
                dragging ? 'border-blue-500 bg-blue-50' : 'border-slate-300 bg-slate-50/60'
              }`}
            >
              <div className="max-w-md">
                <span className="mx-auto grid h-16 w-16 place-items-center rounded-2xl bg-white text-blue-600 shadow-sm"><UploadCloud size={28} /></span>
                <h3 className="mt-5 text-base font-bold text-slate-900">Drop an image here</h3>
                <p className="mt-2 text-sm leading-6 text-slate-500">JPG, PNG, or WEBP · maximum 10 MB</p>
                <input
                  ref={inputRef}
                  id={inputId}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="sr-only"
                  onChange={(event) => selectFile(event.target.files[0])}
                />
                <label htmlFor={inputId} className="mt-6 inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg bg-blue-600 px-5 text-[11px] font-bold text-white transition hover:bg-blue-700">
                  <ImagePlus size={15} /> Browse images
                </label>
                {error && <p role="alert" className="mt-4 text-xs font-semibold text-red-600">{error}</p>}
              </div>
            </div>
          ) : (
            <div>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-blue-50 text-blue-600"><FileImage size={18} /></span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-bold text-slate-800">{file.name}</p>
                    <p className="mt-1 text-[10px] text-slate-400">{formatBytes(file.size)} · ready for secure analysis</p>
                  </div>
                </div>
                <button type="button" onClick={clearFile} className="inline-flex h-9 items-center gap-2 rounded-lg border border-slate-200 px-3 text-[10px] font-bold text-slate-500 hover:border-red-200 hover:bg-red-50 hover:text-red-600">
                  <Trash2 size={14} /> Remove
                </button>
              </div>
              <div className="mt-5 grid min-h-[360px] place-items-center overflow-hidden rounded-xl bg-slate-950 p-4">
                <img src={previewUrl} alt={`Preview of ${file.name}`} className="max-h-[500px] max-w-full rounded-lg object-contain" />
              </div>
            </div>
          )}
        </section>

        <aside className="space-y-5">
          <section className="rounded-xl border border-slate-200 bg-white p-5">
            <p className="dashboard-kicker">File checks</p>
            <ul className="mt-4 space-y-3 text-xs leading-5 text-slate-500">
              <li className="flex gap-2"><Info size={15} className="mt-0.5 shrink-0 text-blue-500" />Supported formats: JPG, PNG and WEBP.</li>
              <li className="flex gap-2"><Info size={15} className="mt-0.5 shrink-0 text-blue-500" />Maximum local preview size: 10 MB.</li>
              <li className="flex gap-2"><LockKeyhole size={15} className="mt-0.5 shrink-0 text-emerald-500" />Only your signed-in account can access saved evidence.</li>
            </ul>
          </section>

          <section className="rounded-xl border border-blue-200 bg-blue-50 p-5">
            <p className="font-mono text-[9px] font-bold uppercase tracking-[0.1em] text-blue-700">AI analysis</p>
            <p className="mt-2 text-xs leading-5 text-blue-900/70">The classifier will estimate authenticity and the localizer will generate a candidate manipulation heatmap.</p>
            {error && <p role="alert" className="mt-3 text-xs font-semibold text-red-600">{error}</p>}
            <button type="button" disabled={!file || submitting} onClick={startAnalysis} className="mt-4 flex h-10 w-full items-center justify-center rounded-lg bg-blue-600 text-[11px] font-bold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-200">
              {submitting ? 'Uploading image…' : 'Start analysis'}
            </button>
          </section>
        </aside>
      </div>
    </>
  )
}
