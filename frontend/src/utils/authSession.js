const TOKEN_KEY = 'tampervision_access_token'
const USER_KEY = 'tampervision_user'

export function saveSession(auth) {
  sessionStorage.setItem(TOKEN_KEY, auth.access_token)
  sessionStorage.setItem(USER_KEY, JSON.stringify(auth.user))
}

export function getStoredToken() {
  return sessionStorage.getItem(TOKEN_KEY)
}

export function getStoredUser() {
  const value = sessionStorage.getItem(USER_KEY)
  if (!value) return null

  try {
    return JSON.parse(value)
  } catch {
    clearSession()
    return null
  }
}

export function clearSession() {
  sessionStorage.removeItem(TOKEN_KEY)
  sessionStorage.removeItem(USER_KEY)
}
