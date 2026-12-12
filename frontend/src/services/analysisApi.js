import { getStoredToken } from '../utils/authSession.js'

export const API_URL = import.meta.env.VITE_API_URL || '/api'

async function authorizedRequest(path, options = {}) {
  const token = getStoredToken()
  let response
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: {
        Authorization: `Bearer ${token}`,
        ...options.headers,
      },
    })
  } catch {
    throw new Error('Cannot reach the TamperVision API. Start FastAPI and try again.')
  }
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    const validationMessage = Array.isArray(body.detail) ? body.detail[0]?.msg : null
    throw new Error(validationMessage || body.detail || 'The request could not be completed.')
  }
  return body
}

export function createAnalysis(file) {
  const form = new FormData()
  form.append('image', file)
  return authorizedRequest('/analyses', { method: 'POST', body: form })
}

export function listAnalyses() {
  return authorizedRequest('/analyses')
}

export function getAnalysis(id) {
  return authorizedRequest(`/analyses/${id}`)
}

export function getDashboardSummary() {
  return authorizedRequest('/analyses/dashboard')
}

export async function fetchAsset(path) {
  const response = await fetch(`${API_URL}${path}`, {
    headers: { Authorization: `Bearer ${getStoredToken()}` },
  })
  if (!response.ok) throw new Error('The protected analysis file is unavailable.')
  return response.blob()
}

export async function downloadAsset(path, filename) {
  const blob = await fetchAsset(path)
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
