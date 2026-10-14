import { useMemo, useState } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  BriefcaseBusiness,
  LockKeyhole,
  Mail,
  ScanFace,
  UserRound,
} from 'lucide-react'
import { getPasswordChecks, validateRegistration } from '../../utils/registrationValidation.js'
import { FieldError, SelectField, TextField } from './FormField.jsx'
import PasswordRules from './PasswordRules.jsx'
import { registerUser } from '../../services/authApi.js'

const initialValues = {
  fullName: '',
  email: '',
  role: '',
  password: '',
  confirmPassword: '',
  acceptedTerms: false,
}

const roleOptions = [
  { value: '', label: 'Select role' },
  { value: 'journalist', label: 'Journalist' },
  { value: 'researcher', label: 'Researcher' },
  { value: 'law-enforcement', label: 'Law enforcement' },
  { value: 'forensic-analyst', label: 'Forensic analyst' },
  { value: 'other', label: 'Other' },
]

export default function RegisterForm({ onVerified, onSignIn }) {
  const [values, setValues] = useState(initialValues)
  const [errors, setErrors] = useState({})
  const [submitted, setSubmitted] = useState(false)
  const [requestError, setRequestError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const passwordChecks = useMemo(() => getPasswordChecks(values.password), [values.password])

  const updateField = (field, value) => {
    const nextValues = { ...values, [field]: value }
    setValues(nextValues)
    if (submitted) setErrors(validateRegistration(nextValues))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    const nextErrors = validateRegistration(values)
    setSubmitted(true)
    setErrors(nextErrors)

    if (Object.keys(nextErrors).length > 0) return

    setRequestError('')
    setSubmitting(true)
    try {
      const user = await registerUser({
        full_name: values.fullName.trim(),
        email: values.email.trim(),
        role: values.role,
        password: values.password,
      })
      onVerified(user)
    } catch (error) {
      setRequestError(error.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="px-6 py-7 sm:px-8 sm:py-8">
      <div className="mb-7 flex items-start justify-between gap-4">
        <div>
          <p className="mb-2 font-mono text-[9px] font-semibold uppercase tracking-[0.19em] text-blue-400">
            New investigator profile
          </p>
          <h2 className="text-2xl font-bold tracking-[-0.035em] text-white">Create your account</h2>
          <p className="mt-2 text-sm leading-6 text-slate-400">Use accurate professional information.</p>
        </div>
        <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl border border-white/10 bg-white/[0.04] text-blue-400">
          <ScanFace size={21} />
        </div>
      </div>

      <div className="space-y-4">
        <TextField
          label="Full name"
          icon={UserRound}
          name="fullName"
          autoComplete="name"
          value={values.fullName}
          onChange={(value) => updateField('fullName', value)}
          placeholder="Jane Doe"
          error={errors.fullName}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label="Professional email"
            icon={Mail}
            name="email"
            type="email"
            autoComplete="email"
            value={values.email}
            onChange={(value) => updateField('email', value)}
            placeholder="name@agency.gov"
            error={errors.email}
          />
          <SelectField
            label="Professional role"
            icon={BriefcaseBusiness}
            name="role"
            value={values.role}
            onChange={(value) => updateField('role', value)}
            options={roleOptions}
            error={errors.role}
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label="Password"
            icon={LockKeyhole}
            name="password"
            type="password"
            autoComplete="new-password"
            value={values.password}
            onChange={(value) => updateField('password', value)}
            placeholder="Create password"
            error={errors.password}
            describedBy="password-rules"
            showError={false}
          />
          <TextField
            label="Confirm password"
            icon={LockKeyhole}
            name="confirmPassword"
            type="password"
            autoComplete="new-password"
            value={values.confirmPassword}
            onChange={(value) => updateField('confirmPassword', value)}
            placeholder="Repeat password"
            error={errors.confirmPassword}
          />
        </div>

        <PasswordRules checks={passwordChecks} error={errors.password} />

        <label className="flex items-start gap-3 pt-1 text-[11px] leading-5 text-slate-500">
          <input
            type="checkbox"
            checked={values.acceptedTerms}
            onChange={(event) => updateField('acceptedTerms', event.target.checked)}
            aria-invalid={Boolean(errors.acceptedTerms)}
            aria-describedby={errors.acceptedTerms ? 'terms-error' : undefined}
            className="mt-0.5 h-3.5 w-3.5 shrink-0 accent-blue-600"
          />
          <span>I confirm this information is accurate and accept the usage and privacy terms.</span>
        </label>
        <FieldError id="terms-error" message={errors.acceptedTerms} />

        {requestError && (
          <p role="alert" className="rounded-lg border border-red-400/20 bg-red-400/10 px-4 py-3 text-xs leading-5 text-red-300">
            {requestError}
          </p>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="flex h-12 w-full items-center justify-center gap-3 rounded-lg bg-blue-600 px-5 font-mono text-[10px] font-bold uppercase tracking-[0.14em] text-white shadow-[0_12px_30px_rgba(37,99,235,0.26)] transition-colors hover:bg-blue-500 disabled:cursor-wait disabled:opacity-60"
        >
          {submitting ? 'Creating account…' : 'Create account'} {!submitting && <ArrowRight size={15} />}
        </button>
      </div>

      <p className="mt-6 text-center text-[11px] leading-5 text-slate-600">
        Already registered?{' '}
        <button type="button" onClick={onSignIn} className="inline-flex items-center gap-1 font-semibold text-blue-400 hover:text-blue-300">
          <ArrowLeft size={11} /> Sign in
        </button>
      </p>
    </form>
  )
}
