import LoginForm from '../components/auth/LoginForm.jsx'
import SecureCard from '../components/auth/SecureCard.jsx'
import AuthLayout from '../components/layout/AuthLayout.jsx'

export default function LoginPage({ onNavigate, onAuthenticated }) {
  return (
    <AuthLayout page="login" onNavigate={onNavigate}>
      <SecureCard>
        <LoginForm onRegister={() => onNavigate('/register')} onAuthenticated={onAuthenticated} />
      </SecureCard>
    </AuthLayout>
  )
}
