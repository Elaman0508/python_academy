import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useApp } from '../App'
import TelegramBlock from '../components/TelegramBlock'

export default function LoginPage() {
  const { login } = useApp()
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      const loggedIn = await login(username, password)
      navigate(loggedIn.is_staff ? '/admin' : '/progress')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-card panel">
        <span className="eyebrow">Вход в аккаунт</span>
        <h1>С возвращением</h1>
        <p className="muted">Войдите, чтобы синхронизировать прогресс между устройствами.</p>
        <form onSubmit={submit}>
          <label>
            Логин
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              required
            />
          </label>
          <label>
            Пароль
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              required
            />
          </label>
          {error && <div className="inline-error">{error}</div>}
          <button className="primary-button full" disabled={loading}>
            {loading ? 'Входим…' : 'Войти'}
          </button>
        </form>
        <TelegramBlock />
        <div className="login-hint">
          Нет аккаунта? <Link to="/register">Зарегистрироваться</Link>
        </div>
      </div>
    </div>
  )
}
