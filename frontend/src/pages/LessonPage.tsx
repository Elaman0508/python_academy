import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import type { StageDetail } from '../types'

export default function LessonPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState<StageDetail | null>(null)
  const [error, setError] = useState('')
  const [starting, setStarting] = useState(false)
  const storageKey = `tickets-done-${slug}`
  const [doneTickets, setDoneTickets] = useState<number[]>(() => {
    try {
      return JSON.parse(localStorage.getItem(storageKey) || '[]') as number[]
    } catch {
      return []
    }
  })

  const toggleTicket = (id: number) => {
    setDoneTickets((current) => {
      const next = current.includes(id) ? current.filter((item) => item !== id) : [...current, id]
      localStorage.setItem(storageKey, JSON.stringify(next))
      return next
    })
  }

  useEffect(() => {
    api.stage(slug).then(setData).catch((err) => setError(err.message))
  }, [slug])

  const start = async () => {
    setStarting(true)
    try {
      await api.start(slug)
      navigate(`/stage/${slug}/test`)
    } catch (err) {
      setError((err as Error).message)
      setStarting(false)
    }
  }

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const { stage, assignments } = data

  return (
    <div className="page lesson-page">
      <button className="back-link" onClick={() => navigate('/')}>
        ← Карта этапов
      </button>

      <section className="lesson-hero">
        <div>
          <span className="eyebrow">Этап {String(stage.order).padStart(2, '0')}</span>
          <h1>{stage.title}</h1>
          <p>{stage.description}</p>
          <div className="lesson-tags">
            <span>{stage.questions} вопросов в банке</span>
            <span>{stage.questions_per_attempt} в попытке</span>
            <span>порог {stage.pass_percent}%</span>
          </div>
        </div>
        <div className="lesson-action">
          {stage.passed && <div className="passed-mark">Этап сдан · {stage.best}%</div>}
          {!stage.unlocked ? (
            <div className="locked-note">Сдайте предыдущий этап, чтобы открыть этот.</div>
          ) : (
            <button className="primary-button" onClick={start} disabled={starting}>
              {starting ? 'Готовим вопросы…' : stage.passed ? 'Пройти ещё раз' : 'Начать тест'}
              <span>→</span>
            </button>
          )}
        </div>
      </section>

      <div className="lesson-layout">
        <article className="panel lesson-content">
          <h2>Теория</h2>
          <div className="prose">{stage.lesson}</div>

          {stage.code && (
            <div className="code-block">
              <div className="code-head">
                <span>Пример</span>
                <span>Python</span>
              </div>
              <pre>{stage.code}</pre>
              {stage.output && (
                <div className="code-output">
                  <span>Вывод</span>
                  <code>{stage.output}</code>
                </div>
              )}
            </div>
          )}
        </article>

        <aside className="panel tasks-panel">
          <h2>Билеты практики</h2>
          <p className="muted">Решите каждый билет сами в редакторе кода, затем отметьте его. Ответов здесь нет — только честная практика.</p>
          <div className="ticket-list">
            {assignments.map((item, index) => {
              const done = doneTickets.includes(item.id)
              return (
                <div key={item.id} className={`ticket${done ? ' done' : ''}`}>
                  <div className="ticket-head">
                    <span className="ticket-number">Билет № {String(index + 1).padStart(2, '0')}</span>
                    <button className={`ticket-toggle${done ? ' on' : ''}`} onClick={() => toggleTicket(item.id)}>
                      {done ? '✓ Решено' : 'Отметить решённым'}
                    </button>
                  </div>
                  <strong className="ticket-title">{item.title}</strong>
                  {item.description && <p>{item.description}</p>}
                  {item.hint && <p className="hint"><strong>Подсказка (видит только учитель):</strong> {item.hint}</p>}
                  {item.answer && <p className="answer"><strong>Ответ (видит только учитель):</strong> {item.answer}</p>}
                </div>
              )
            })}
            {!assignments.length && <p className="muted">Для этого этапа билетов нет.</p>}
          </div>
          {assignments.length > 0 && (
            <div className="ticket-progress">
              Решено {assignments.filter((item) => doneTickets.includes(item.id)).length} из {assignments.length}
            </div>
          )}
        </aside>
      </div>

      {data.results.length > 0 && (
        <section className="panel recent-block">
          <h2>Последние попытки</h2>
          <div className="mini-results">
            {data.results.map((result) => (
              <div key={result.id} className={`mini-result ${result.passed ? 'ok' : 'bad'}`}>
                <strong>{result.score}%</strong>
                <span>{result.duration || '—'} · {new Date(result.created_at).toLocaleDateString('ru-RU')}</span>
                {result.is_practice && <small className="muted">тренировка</small>}
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
