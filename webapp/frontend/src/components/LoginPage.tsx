import { type FormEvent, useState } from 'react'
import { LogIn } from 'lucide-react'
import { apiFetch } from '../lib/api'
import BrandLogo from './BrandLogo'

export default function LoginPage({ onAuthenticated }: { onAuthenticated: () => Promise<void> }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  async function submitLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsSubmitting(true)
    setMessage(null)

    try {
      const response = await apiFetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      })

      if (!response.ok) {
        throw new Error('The username or password did not match.')
      }

      await onAuthenticated()
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Login failed.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="app-shell centered-state login-shell">
      <form className="login-panel" onSubmit={submitLogin}>
        <div className="login-icon">
          <BrandLogo size="lg" />
        </div>
        <h1>MLB Picks</h1>
        <p className="muted">Sign in to view picks, bankroll, pipeline controls, and automation status.</p>

        <label className="filter-control">
          <span>Username</span>
          <input
            autoComplete="username"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            required
          />
        </label>

        <label className="filter-control">
          <span>Password</span>
          <input
            autoComplete="current-password"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </label>

        <button className="primary-button" disabled={isSubmitting} type="submit">
          <LogIn size={18} />
          {isSubmitting ? 'Signing in...' : 'Sign in'}
        </button>

        {message ? <p className="action-message danger-message">{message}</p> : null}
      </form>
    </main>
  )
}
