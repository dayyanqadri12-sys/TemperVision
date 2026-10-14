import { useState } from 'react'
import RegisterForm from '../components/auth/RegisterForm.jsx'
import RegistrationSuccess from '../components/auth/RegistrationSuccess.jsx'
import SecureCard from '../components/auth/SecureCard.jsx'
import AuthLayout from '../components/layout/AuthLayout.jsx'

export default function RegisterPage({ onNavigate }) {
  const [verifiedProfile, setVerifiedProfile] = useState(null)
  const goToSignIn = () => onNavigate('/')

  return (
    <AuthLayout page="register" onNavigate={onNavigate}>
      <SecureCard status={verifiedProfile ? 'Registration check: passed' : 'Enrollment channel: ready'}>
        {verifiedProfile ? (
          <RegistrationSuccess profile={verifiedProfile} onSignIn={goToSignIn} />
        ) : (
          <RegisterForm onVerified={setVerifiedProfile} onSignIn={goToSignIn} />
        )}
      </SecureCard>
    </AuthLayout>
  )
}
