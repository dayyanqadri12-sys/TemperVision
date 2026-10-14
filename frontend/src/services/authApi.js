const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

async function request(path, options = {}) {
  let response

  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    })
  } catch {
    throw new Error('Cannot reach the TamperVision API. Start the FastAPI server and try again.')
  }

  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    const validationMessage = Array.isArray(body.detail) ? body.detail[0]?.msg : null
    throw new Error(validationMessage || body.detail || 'The request could not be completed.')
  }

  return body
}

export function registerUser(profile) {
  return request('/auth/register', {
    method: 'POST',
    body: JSON.stringify(profile),
  })
}

export function loginUser(credentials) {
  return request('/auth/login', {
    method: 'POST',
    body: JSON.stringify(credentials),
  })
}

export function getCurrentUser(token) {
  return request('/auth/me', {
    headers: { Authorization: `Bearer ${token}` },
  })
}
