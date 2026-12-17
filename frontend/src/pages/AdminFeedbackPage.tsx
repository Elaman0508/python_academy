import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import type { AdminFeedbackResponse, FeedbackItem } from '../types'
import { dateLocale } from '../i18n'

const formatDate = (value: string) =>
  new Date(value).toLocaleString(dateLocale(), { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

function FeedbackRow({ item, onSaved }: { item: FeedbackItem; onSaved: () => void }) {
  const [reply, setReply] = useState(item.reply)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const save = async (body: { reply?: string; status?: string }) => {
    setBusy(true)
    setError('')
    try {
      await api.updateFeedback(item.id, body)
      onSaved()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="feedback-card">
      <div className="feedback-meta">
        <span className={`status-pill fb-${item.status}`}>{item.status_label}</span>
        <span>{item.category_label}</span>
        {item.user ? (
          <Link to={`/admin/student/${item.user.id}`}>@{item.user.username}</Link>
        ) : (
          <span className="muted">Гость{item.contact ? ` · ${item.contact}` : ''}</span>
        )}
        <span className="muted">{formatDate(item.created_at)}</span>
        {item.page && <code className="muted">{item.page}</code>}
      </div>
      <p className="feedback-text">{item.message}</p>
      <textarea
        className="feedback-reply-input"
        rows={2}
        value={reply}
        maxLength={2000}
        placeholder={item.user ? 'Ответ ученику (он увидит его в «Поддержке»)' : 'Заметка (гость не увидит ответ без аккаунта)'}
        onChange={(event) => setReply(event.target.value)}
      />
      {error && <div className="inline-error">{error}</div>}
      <div className="feedback-actions">
        <button className="primary-button small" disabled={busy || !reply.trim() || reply === item.reply} onClick={() => save({ reply })}>
          Ответить
        </button>
        {item.status !== 'closed' ? (
          <button className="ghost-button small" disabled={busy} onClick={() => save({ reply, status: 'closed' })}>
            Закрыть
          </button>
        ) : (
          <button className="ghost-button small" disabled={busy} onClick={() => save({ status: 'new' })}>
            Открыть снова
          </button>
        )}
      </div>
    </article>
  )
}

export default function AdminFeedbackPage() {
  const { refresh } = useApp()
  const [status, setStatus] = useState('new')
  const [data, setData] = useState<AdminFeedbackResponse | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api.adminFeedback(status).then(setData).catch((err) => setError(err.message))
  }, [status])

  useEffect(load, [load])

  const onSaved = () => {
    load()
    void refresh()
  }

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const total = Object.values(data.counts).reduce((sum, n) => sum + n, 0)
  const tabs = [...data.statuses, { value: '', label: 'Все' }]

  return (
    <div className="page admin-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Обращения</h1>
          <p>Ошибки, вопросы и идеи от учеников.</p>
        </div>
      </section>

      <div className="tab-row">
        {tabs.map((tab) => (
          <button
            key={tab.value || 'all'}
            className={`tab-button${status === tab.value ? ' active' : ''}`}
            onClick={() => setStatus(tab.value)}
          >
            {tab.label}
            <span>{tab.value ? data.counts[tab.value as keyof typeof data.counts] : total}</span>
          </button>
        ))}
      </div>

      <section className="panel">
        {data.items.length === 0 ? (
          <p className="muted">Здесь пусто.</p>
        ) : (
          <div className="feedback-list">
            {data.items.map((item) => (
              <FeedbackRow key={`${item.id}-${item.updated_at}`} item={item} onSaved={onSaved} />
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
