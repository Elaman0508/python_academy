import { useEffect, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import Avatar from '../components/Avatar'
import RunPython from '../components/RunPython'
import type { FinalProject } from '../types'

function ProjectCard({ item }: { item: FinalProject }) {
  const { user } = useApp()
  const [open, setOpen] = useState(false)
  const [likes, setLikes] = useState({ count: item.likes, liked: item.liked })
  const own = item.author.id === user.id

  const like = async () => {
    const result = await api.likeProject(item.id)
    setLikes({ count: result.likes, liked: result.liked })
  }

  return (
    <article className="panel gallery-card">
      <div className="gallery-author">
        <Avatar name={item.author.display_name} url={item.author.avatar_url} size="small" />
        <Link to={`/students/${item.author.id}`}>{item.author.display_name}</Link>
      </div>
      <h3 data-no-translate>{item.title}</h3>
      <p className="muted" data-no-translate>{item.description}</p>
      <div className="gallery-actions">
        <button className={`like-button${likes.liked ? ' liked' : ''}`} onClick={like} disabled={own}
          title={own ? 'Свой проект лайкнуть нельзя' : undefined}>
          {likes.liked ? '❤️' : '🤍'} {likes.count}
        </button>
        <button className="ghost-button small" onClick={() => setOpen((value) => !value)}>
          {open ? 'Скрыть код' : 'Открыть и запустить'}
        </button>
      </div>
      {open && (
        <>
          <pre className="question-code">{item.code}</pre>
          <RunPython code={item.code} sampleInput={item.sample_input} />
        </>
      )}
    </article>
  )
}

export default function GalleryPage() {
  const { user } = useApp()
  const [items, setItems] = useState<FinalProject[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (user.is_authenticated) api.gallery().then((data) => setItems(data.items)).catch((err) => setError(err.message))
  }, [user.is_authenticated])

  if (!user.is_authenticated) return <Navigate to="/login" replace />
  if (error) return <div className="error-state">{error}</div>
  if (!items) return <div className="skeleton-page" />

  return (
    <div className="page gallery-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Галерея проектов</h1>
          <p>Итоговые проекты учеников, принятые учителем. Запускайте их прямо здесь и ставьте лайки.</p>
        </div>
        {!user.is_staff && <Link to="/project" className="primary-button">Мой проект</Link>}
      </section>
      {items.length === 0 ? (
        <p className="panel muted">Пока здесь пусто. Станьте первым — сдайте итоговый проект!</p>
      ) : (
        <div className="gallery-grid">
          {items.map((item) => <ProjectCard key={item.id} item={item} />)}
        </div>
      )}
    </div>
  )
}
