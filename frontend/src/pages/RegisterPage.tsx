import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useApp } from '../App'
import TelegramBlock from '../components/TelegramBlock'

export default function RegisterPage() {
  const { register } = useApp()
  const navigate = useNavigate()
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [password2, setPassword2] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    if (password !== password2) {
      setError('Пароли не совпадают')
      return
    }
    setLoading(true)
    try {
      await register({ username, password, first_name: firstName, last_name: lastName })
      navigate('/progress')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-card panel">
        <span className="eyebrow">Регистрация</span>
        <h1>Создать аккаунт</h1>
        <p className="muted">
          С аккаунтом прогресс, XP и значки сохраняются и доступны с любого устройства.
        </p>
        <form onSubmit={submit}>
          <div className="name-row">
            <label>
              Имя
              <input
                value={firstName}
                onChange={(event) => setFirstName(event.target.value)}
                autoComplete="given-name"
                maxLength={60}
                required
              />
            </label>
            <label>
              Фамилия
              <input
                value={lastName}
                onChange={(event) => setLastName(event.target.value)}
                autoComplete="family-name"
                maxLength={60}
              />
            </label>
          </div>
          <label>
            Логин (для входа)
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              maxLength={150}
              required
            />
          </label>
          <label>
            Пароль
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="new-password"
              minLength={8}
              required
            />
          </label>
          <label>
            Повторите пароль
            <input
              type="password"
              value={password2}
              onChange={(event) => setPassword2(event.target.value)}
              autoComplete="new-password"
              minLength={8}
              required
            />
          </label>
          {error && <div className="inline-error">{error}</div>}
          <button className="primary-button full" disabled={loading}>
            {loading ? 'Создаём…' : 'Зарегистрироваться'}
          </button>
        </form>
        <TelegramBlock />
        <div className="login-hint">
          Пароль — минимум 8 символов, не только цифры и не слишком простой.
          <br />
          Уже есть аккаунт? <Link to="/login">Войти</Link>
        </div>
      </div>
    </div>
  )
}
