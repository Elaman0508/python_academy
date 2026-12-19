import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import Markdown from '../components/Markdown'
import SubmissionBadge from '../components/SubmissionBadge'
import type { StageDetail, Submission } from '../types'
import { dateLocale } from '../i18n'

export default function LessonPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState<StageDetail | null>(null)
  const [error, setError] = useState('')
  const [starting, setStarting] = useState(false)
  const [submissions, setSubmissions] = useState<Record<number, Submission | null>>({})

  useEffect(() => {
    api.practice()
      .then((overview) => {
        const map: Record<number, Submission | null> = {}
        overview.stages.forEach((group) => group.tasks.forEach((task) => { map[task.id] = task.submission }))
        setSubmissions(map)
      })
      .catch(() => setSubmissions({}))
  }, [slug])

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
          <Markdown text={stage.lesson} />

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
          <h2>Практика</h2>
          <p className="muted">Решите задания сами и отправьте учителю на проверку — он поставит оценку.</p>
          <div className="ticket-list">
            {assignments.map((item, index) => {
              const submission = submissions[item.id] ?? null
              return (
                <Link key={item.id} to={`/practice/${item.id}`} className={`ticket${submission?.status === 'accepted' ? ' done' : ''}`}>
                  <div className="ticket-head">
                    <span className="ticket-number">{index >= 5 ? 'Мини-проект' : `Задание ${String(index + 1).padStart(2, '0')}`}</span>
                    <SubmissionBadge submission={submission} />
                  </div>
                  <strong className="ticket-title">{item.title}</strong>
                  {item.description && <p>{item.description}</p>}
                </Link>
              )
            })}
            {!assignments.length && <p className="muted">Для этого этапа заданий нет.</p>}
          </div>
        </aside>
      </div>

      {data.results.length > 0 && (
        <section className="panel recent-block">
          <h2>Последние попытки</h2>
          <div className="mini-results">
            {data.results.map((result) => (
              <div key={result.id} className={`mini-result ${result.passed ? 'ok' : 'bad'}`}>
                <strong>{result.score}%</strong>
                <span>{result.duration || '—'} · {new Date(result.created_at).toLocaleDateString(dateLocale())}</span>
                {result.is_practice && <small className="muted">тренировка</small>}
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
