const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/

export function getPasswordChecks(password) {
  return [
    { label: '8+ characters', met: password.length >= 8 },
    { label: 'Upper & lowercase', met: /[a-z]/.test(password) && /[A-Z]/.test(password) },
    { label: 'One number', met: /\d/.test(password) },
    { label: 'One symbol', met: /[^A-Za-z0-9]/.test(password) },
  ]
}

export function validateRegistration(values) {
  const errors = {}

  if (values.fullName.trim().length < 3) {
    errors.fullName = 'Enter your full name.'
  }

  if (!emailPattern.test(values.email.trim())) {
    errors.email = 'Enter a valid email address.'
  }

  if (!values.role) {
    errors.role = 'Select your professional role.'
  }

  if (getPasswordChecks(values.password).some((check) => !check.met)) {
    errors.password = 'Your password must meet every security requirement.'
  }

  if (!values.confirmPassword) {
    errors.confirmPassword = 'Confirm your password.'
  } else if (values.confirmPassword !== values.password) {
    errors.confirmPassword = 'The passwords do not match.'
  }

  if (!values.acceptedTerms) {
    errors.acceptedTerms = 'You must accept the usage and privacy terms.'
  }

  return errors
}
