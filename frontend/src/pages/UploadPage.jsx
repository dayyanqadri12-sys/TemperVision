import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { FileImage, ImagePlus, Info, LockKeyhole, Trash2, UploadCloud } from 'lucide-react'
import PageHeader from '../components/dashboard/PageHeader.jsx'

const allowedTypes = new Set(['image/jpeg', 'image/png', 'image/webp'])
const maximumFileSize = 10 * 1024 * 1024

function formatBytes(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function UploadPage() {
  const inputId = useId()
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [dragging, setDragging] = useState(false)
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

  return (
    <>
      <PageHeader
        eyebrow="New analysis"
        title="Prepare an image for verification"
        description="Choose and preview an image locally. The image is not uploaded or analyzed in this phase."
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
                    <p className="mt-1 text-[10px] text-slate-400">{formatBytes(file.size)} · local preview only</p>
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
              <li className="flex gap-2"><LockKeyhole size={15} className="mt-0.5 shrink-0 text-emerald-500" />The selected file stays in your browser.</li>
            </ul>
          </section>

          <section className="rounded-xl border border-amber-200 bg-amber-50 p-5">
            <p className="font-mono text-[9px] font-bold uppercase tracking-[0.1em] text-amber-700">Analysis phase not enabled</p>
            <p className="mt-2 text-xs leading-5 text-amber-800/80">Image processing and AI verification will be implemented separately so each step can be explained and tested.</p>
            <button type="button" disabled className="mt-4 flex h-10 w-full cursor-not-allowed items-center justify-center rounded-lg bg-amber-200 text-[11px] font-bold text-amber-600">
              Start analysis — unavailable
            </button>
          </section>
        </aside>
      </div>
    </>
  )
}
