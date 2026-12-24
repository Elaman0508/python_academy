import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useApp } from '../App'
import TelegramLogin from './TelegramLogin'

// "Or sign in with Telegram" under the login and register forms.
export default function TelegramBlock() {
  const { telegramBot, telegramLogin } = useApp()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  if (!telegramBot) return null

  const onAuth = async (data: Record<string, unknown>) => {
    setError('')
    try {
      const result = await telegramLogin(data)
      navigate(result.user.is_staff ? '/admin' : result.created ? '/account' : '/progress')
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <div className="telegram-block">
      <span className="muted small">или</span>
      <TelegramLogin bot={telegramBot} onAuth={onAuth} />
      <small className="muted">Бот будет присылать оценки и ответы учителя.</small>
      {error && <div className="inline-error">{error}</div>}
    </div>
  )
}
