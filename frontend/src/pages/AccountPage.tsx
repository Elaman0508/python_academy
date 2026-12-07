import { useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'

export default function AccountPage() {
  const { user } = useApp()
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [newPassword2, setNewPassword2] = useState('')
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const [loading, setLoading] = useState(false)

  if (!user.is_authenticated) return <Navigate to="/login" replace />

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setDone(false)
    if (newPassword !== newPassword2) {
      setError('Новые пароли не совпадают')
      return
    }
    setLoading(true)
    try {
      await api.changePassword(oldPassword, newPassword)
      setOldPassword('')
      setNewPassword('')
      setNewPassword2('')
      setDone(true)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-card panel">
        <span className="eyebrow">Аккаунт @{user.username}</span>
        <h1>Сменить пароль</h1>
        <p className="muted">Если учитель выдал вам временный пароль, замените его на свой.</p>
        <form onSubmit={submit}>
          <label>
            Текущий пароль
            <input type="password" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} autoComplete="current-password" required />
          </label>
          <label>
            Новый пароль
            <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} autoComplete="new-password" minLength={8} required />
          </label>
          <label>
            Повторите новый пароль
            <input type="password" value={newPassword2} onChange={(e) => setNewPassword2(e.target.value)} autoComplete="new-password" minLength={8} required />
          </label>
          {error && <div className="inline-error">{error}</div>}
          {done && <div className="inline-success">Пароль изменён.</div>}
          <button className="primary-button full" disabled={loading}>
            {loading ? 'Сохраняем…' : 'Сменить пароль'}
          </button>
        </form>
      </div>
    </div>
  )
}
