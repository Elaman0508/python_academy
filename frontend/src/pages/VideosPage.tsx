import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import { t } from '../i18n'
import type { VideoLesson } from '../types'

export default function VideosPage() {
  const { user } = useApp()
  const [items, setItems] = useState<VideoLesson[] | null>(null)
  const [currentId, setCurrentId] = useState<number | null>(null)
  const [title, setTitle] = useState('')
  const [url, setUrl] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [formError, setFormError] = useState('')

  const load = useCallback(
    () => api.videos().then((data) => setItems(data.items)).catch((err) => setError(err.message)),
    [],
  )

  useEffect(() => {
    if (user.is_authenticated) void load()
  }, [user.is_authenticated, load])

  const add = async (event: FormEvent) => {
    event.preventDefault()
    setSaving(true)
    setFormError('')
    try {
      const { item } = await api.addVideo(title, url)
      setTitle('')
      setUrl('')
      await load()
      setCurrentId(item.id)
    } catch (err) {
      setFormError((err as Error).message)
    } finally {
      setSaving(false)
    }
  }

  const hide = async (id: number) => {
    if (!window.confirm(t('Убрать это видео?'))) return
    try {
      await api.hideVideo(id)
      await load()
    } catch (err) {
      setFormError((err as Error).message)
    }
  }

  if (!user.is_authenticated) {
    return <div className="error-state"><span><Link to="/login">Войдите</Link>, чтобы смотреть видеоуроки.</span></div>
  }
  if (error) return <div className="error-state">{error}</div>
  if (!items) return <div className="skeleton-page" />

  const current = items.find((item) => item.id === currentId) ?? items[0]

  return (
    <div className="page videos-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Видеоуроки</h1>
          <p>Смотрите уроки учителя прямо на сайте.</p>
        </div>
      </section>

      {current ? (
        <div className="video-layout">
          <section className="panel video-main">
            {/* YouTube refuses to play without a referrer, hence the explicit policy. */}
            <iframe
              key={current.id}
              className="video-frame"
              src={`https://www.youtube-nocookie.com/embed/${current.youtube_id}?rel=0`}
              title={current.title}
              allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen"
              referrerPolicy="strict-origin-when-cross-origin"
              allowFullScreen
            />
            <h2 data-no-translate>{current.title}</h2>
          </section>
          <aside className="panel video-list">
            <h2>Все уроки</h2>
            {items.map((item, index) => (
              <div key={item.id} className={`video-row${item.id === current.id ? ' active' : ''}`}>
                <button className="video-pick" onClick={() => setCurrentId(item.id)} aria-current={item.id === current.id}>
                  <span className="ticket-number">{`Урок ${index + 1}`}</span>
                  <strong data-no-translate>{item.title}</strong>
                </button>
                {user.is_staff && <button className="ghost-button small" onClick={() => hide(item.id)}>Убрать</button>}
              </div>
            ))}
          </aside>
        </div>
      ) : (
        <p className="panel muted">Видеоуроков пока нет.</p>
      )}

      {user.is_staff && (
        <form className="panel video-form" onSubmit={add}>
          <h2>Добавить видео</h2>
          <input className="note-input" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Название урока" maxLength={160} required />
          <input className="note-input" value={url} onChange={(event) => setUrl(event.target.value)} placeholder="Ссылка на YouTube" required />
          <button className="primary-button small" disabled={saving}>Добавить</button>
          {formError && <div className="inline-error">{formError}</div>}
        </form>
      )}
    </div>
  )
}
