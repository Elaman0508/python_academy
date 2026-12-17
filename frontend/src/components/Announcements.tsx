import { useEffect, useState } from 'react'
import { api } from '../api'
import { useApp } from '../App'
import type { Announcement } from '../types'
import { dateLocale, t } from '../i18n'

export default function Announcements() {
  const { user } = useApp()
  const [items, setItems] = useState<Announcement[]>([])
  const [text, setText] = useState('')
  const [error, setError] = useState('')

  const load = () => api.announcements().then((data) => setItems(data.items)).catch(() => setItems([]))

  useEffect(() => {
    void load()
  }, [])

  const publish = async () => {
    setError('')
    try {
      await api.addAnnouncement(text)
      setText('')
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  const hide = async (id: number) => {
    if (!window.confirm(t('Убрать это объявление?'))) return
    await api.hideAnnouncement(id)
    await load()
  }

  if (!items.length && !user.is_staff) return null

  return (
    <section className="announcements">
      {items.map((item) => (
        <div key={item.id} className="announcement">
          <span className="announcement-mark">!</span>
          <div>
            <p data-no-translate>{item.text}</p>
            <small>{item.author || 'Учитель'} · {new Date(item.created_at).toLocaleDateString(dateLocale())}</small>
          </div>
          {user.is_staff && <button className="ghost-button small" onClick={() => hide(item.id)}>Убрать</button>}
        </div>
      ))}
      {user.is_staff && (
        <div className="announcement-form">
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder="Новое объявление для всех учеников, например: «Завтра экзамен по билетам 1–5»"
            rows={2}
            maxLength={1000}
          />
          <button className="primary-button small" onClick={publish} disabled={!text.trim()}>Опубликовать</button>
          {error && <div className="inline-error">{error}</div>}
        </div>
      )}
    </section>
  )
}
