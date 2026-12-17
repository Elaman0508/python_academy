import { useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import type { FeedbackItem, Option } from '../types'
import { dateLocale } from '../i18n'

const formatDate = (value: string) =>
  new Date(value).toLocaleString(dateLocale(), { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

export default function SupportPage() {
  const { user } = useApp()
  const [params] = useSearchParams()
  const [items, setItems] = useState<FeedbackItem[]>([])
  const [categories, setCategories] = useState<Option[]>([])
  const [category, setCategory] = useState(params.get('category') || 'bug')
  const [message, setMessage] = useState(params.get('text') || '')
  const [contact, setContact] = useState('')
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)
  const [loading, setLoading] = useState(false)
  const page = params.get('from') || ''

  const load = () =>
    api.feedbackList().then((data) => {
      setItems(data.items)
      setCategories(data.categories)
    })

  useEffect(() => {
    load().catch((err) => setError(err.message))
  }, [])

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    setSent(false)
    try {
      await api.sendFeedback({ category, message, page, contact })
      setMessage('')
      setSent(true)
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="page support-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Поддержка</h1>
          <p>Нашли ошибку, что-то неудобно или есть идея? Напишите — я читаю каждое сообщение.</p>
        </div>
      </section>

      <div className="support-grid">
        <section className="panel support-form">
          <form onSubmit={submit}>
            <label>
              Тема
              <select value={category} onChange={(event) => setCategory(event.target.value)}>
                {categories.map((option) => (
                  <option key={option.value} value={option.value}>{option.label}</option>
                ))}
              </select>
            </label>
            <label>
              Сообщение
              <textarea
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                rows={6}
                maxLength={2000}
                placeholder="Что случилось, на какой странице, что вы ожидали увидеть…"
                required
              />
              <small className="muted">{message.length}/2000</small>
            </label>
            {!user.is_authenticated && (
              <label>
                Как с вами связаться (необязательно)
                <input
                  value={contact}
                  onChange={(event) => setContact(event.target.value)}
                  maxLength={150}
                  placeholder="Имя, Telegram или телефон"
                />
              </label>
            )}
            {error && <div className="inline-error">{error}</div>}
            {sent && <div className="inline-success">Спасибо! Сообщение отправлено.</div>}
            <button className="primary-button full" disabled={loading}>
              {loading ? 'Отправляем…' : 'Отправить'}
            </button>
          </form>
          {!user.is_authenticated && (
            <p className="muted support-note">
              <Link to="/register">Зарегистрируйтесь</Link>, чтобы видеть ответы на свои обращения с любого устройства.
            </p>
          )}
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">История</span>
              <h2>Мои обращения</h2>
            </div>
          </div>
          {items.length === 0 ? (
            <p className="muted">Пока нет обращений.</p>
          ) : (
            <div className="feedback-list">
              {items.map((item) => (
                <article key={item.id} className="feedback-card">
                  <div className="feedback-meta">
                    <span className={`status-pill fb-${item.status}`}>{item.status_label}</span>
                    <span>{item.category_label}</span>
                    <span className="muted">{formatDate(item.created_at)}</span>
                  </div>
                  <p className="feedback-text">{item.message}</p>
                  {item.reply && (
                    <div className="feedback-reply">
                      <strong>Ответ:</strong>
                      <p>{item.reply}</p>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
