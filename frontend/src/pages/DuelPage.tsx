import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import Avatar from '../components/Avatar'
import type { Duel, Question } from '../types'
import { t } from '../i18n'

const optionText = (item: Question, keys: string[] | undefined) =>
  item.options
    .filter((option) => keys?.includes(option.key))
    .map((option) => `${option.key.toUpperCase()}. ${option.label}`)
    .join('; ') || '—'

function DuelResult({ duel }: { duel: Duel }) {
  const { user } = useApp()
  const navigate = useNavigate()
  const title =
    duel.outcome === 'win' ? 'Победа! 🏆'
      : duel.outcome === 'loss' ? 'В этот раз соперник сильнее'
        : duel.outcome === 'draw' ? 'Ничья'
          : duel.status === 'pending' ? 'Ваша часть сыграна' : duel.status_label
  return (
    <>
      <section className={`panel duel-board ${duel.outcome ?? 'pending'}`}>
        <span className="eyebrow">Дуэль · {duel.stage}</span>
        <h1>{title}</h1>
        <div className="duel-versus">
          <div>
            <Avatar name={user.display_name} url={user.avatar_url} size="huge" />
            <strong>Вы</strong>
            <span className="duel-big">{duel.me.correct ?? '—'}/{duel.total}</span>
            <small>{duel.me.duration || '—'}</small>
          </div>
          <span className="duel-vs">VS</span>
          <div>
            <Avatar name={duel.rival.display_name} url={duel.rival.avatar_url} size="huge" />
            <strong>{duel.rival.display_name}</strong>
            <span className="duel-big">
              {duel.them.finished && duel.them.correct !== null ? `${duel.them.correct}/${duel.total}` : '…'}
            </span>
            <small>{duel.them.finished ? duel.them.duration || '—' : 'ещё не сыграл(а)'}</small>
          </div>
        </div>
        {duel.status === 'pending' && (
          <p className="muted">Результат появится, когда соперник ответит. Мы покажем его в разделе «Дуэли».</p>
        )}
        {duel.outcome && <span className="xp-badge">+{duel.xp} XP</span>}
        <div className="hero-actions">
          <button className="ghost-button" onClick={() => navigate('/duels')}>← Все дуэли</button>
          <button className="ghost-button" onClick={() => navigate('/leaderboard')}>Вызвать ещё кого-то</button>
        </div>
      </section>

      {duel.review && (
        <>
          <section className="section-head">
            <div>
              <span className="eyebrow">Разбор</span>
              <h2>Ваши ответы</h2>
            </div>
          </section>
          <div className="review-list">
            {duel.review.map((item, index) => (
              <article key={item.id} className={`panel review-item ${item.is_correct ? 'ok' : 'bad'}`}>
                <div className="review-head">
                  <span>Вопрос {index + 1}</span>
                  <span className={item.is_correct ? 'mark-ok' : 'mark-bad'}>
                    {item.is_correct ? 'Верно' : 'Ошибка'}
                  </span>
                </div>
                <h3>{item.text}</h3>
                {item.code && <pre className="question-code">{item.code}</pre>}
                <div className="review-answers">
                  <div><small>Ваш ответ</small><strong>{optionText(item, item.selected)}</strong></div>
                  {!item.is_correct && (
                    <div><small>Правильный ответ</small><strong>{optionText(item, item.correct)}</strong></div>
                  )}
                </div>
                {item.explanation && <p className="explanation">{item.explanation}</p>}
              </article>
            ))}
          </div>
        </>
      )}
    </>
  )
}

export default function DuelPage() {
  const { id = '' } = useParams()
  const { user, refresh } = useApp()
  const [duel, setDuel] = useState<Duel | null>(null)
  const [questions, setQuestions] = useState<Question[] | null>(null)
  const [startedAt, setStartedAt] = useState<number>(0)
  const [answers, setAnswers] = useState<Record<string, string[]>>({})
  const [current, setCurrent] = useState(0)
  const [now, setNow] = useState(Date.now())
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const begin = useCallback(async () => {
    setBusy(true)
    setError('')
    try {
      const data = await api.startDuel(Number(id))
      setDuel(data.duel)
      setQuestions(data.questions)
      setStartedAt(new Date(data.started_at).getTime())
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }, [id])

  useEffect(() => {
    if (!user.is_authenticated) return
    api.duel(Number(id))
      .then((data) => {
        setDuel(data.duel)
        // Already opened before: continue right away, the clock is running.
        if (data.duel.can_play && data.duel.me.started) void begin()
      })
      .catch((err) => setError(err.message))
  }, [id, user.is_authenticated, begin])

  useEffect(() => {
    if (!questions) return
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [questions])

  if (!user.is_authenticated) {
    return <div className="error-state"><Link to="/login">Войдите</Link>, чтобы играть дуэли.</div>
  }
  if (error && !duel) return <div className="error-state">{error}</div>
  if (!duel) return <div className="skeleton-page" />

  if (!duel.can_play) {
    return <div className="page duel-page"><DuelResult duel={duel} /></div>
  }

  if (!questions) {
    return (
      <div className="page duel-page">
        <section className="panel duel-board">
          <span className="eyebrow">Дуэль · {duel.stage}</span>
          <h1>Вы против {duel.rival.display_name}</h1>
          <p>
            {duel.total} вопросов. Побеждает тот, у кого больше правильных ответов, при равенстве — кто
            быстрее. Таймер запустится, как только вы нажмёте «Начать», и не остановится, даже если закрыть
            страницу.
          </p>
          <div className="hero-actions">
            <button className="primary-button" onClick={begin} disabled={busy}>
              {busy ? 'Готовим вопросы…' : 'Начать дуэль'} <span>⚔️</span>
            </button>
            <Link to="/duels" className="ghost-button">Позже</Link>
          </div>
          {error && <div className="inline-error">{error}</div>}
        </section>
      </div>
    )
  }

  const question = questions[current]
  const answered = Object.values(answers).filter((value) => value.length).length
  const selected = answers[String(question.id)] || []
  const elapsed = Math.max(0, Math.floor((now - startedAt) / 1000))
  const clock = `${String(Math.floor(elapsed / 60)).padStart(2, '0')}:${String(elapsed % 60).padStart(2, '0')}`

  const choose = (key: string) => {
    setAnswers((state) => {
      const existing = state[String(question.id)] || []
      const next = question.kind === 'multiple'
        ? existing.includes(key) ? existing.filter((item) => item !== key) : [...existing, key]
        : [key]
      return { ...state, [String(question.id)]: next }
    })
  }

  const submit = async () => {
    if (answered < questions.length && !window.confirm(t('Есть вопросы без ответа. Всё равно завершить?'))) return
    setBusy(true)
    try {
      const data = await api.submitDuel(duel.id, answers)
      setDuel(data.duel)
      setQuestions(null)
      await refresh()
      window.scrollTo(0, 0)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page test-page">
      <div className="test-top">
        <div>
          <span className="eyebrow">Дуэль · {duel.stage}</span>
          <h1>Вы против {duel.rival.display_name}</h1>
        </div>
        <div className="test-status">
          <span className="timer">⏱ {clock}</span>
          <span className="counter">{answered}/{questions.length} отвечено</span>
        </div>
      </div>
      <div className="progress-track">
        <span style={{ width: `${(answered / questions.length) * 100}%` }} />
      </div>
      <div className="test-layout">
        <article className="panel question-card">
          <div className="question-head">
            <span className="question-index">Вопрос {current + 1}</span>
            {question.kind === 'multiple' && <span className="kind-pill">Несколько ответов</span>}
          </div>
          <h2>{question.text}</h2>
          {question.code && <pre className="question-code">{question.code}</pre>}
          <div className="options">
            {question.options.map((option) => (
              <button
                key={option.key}
                className={`option${selected.includes(option.key) ? ' selected' : ''}`}
                onClick={() => choose(option.key)}
              >
                <span className="option-key">{option.key.toUpperCase()}</span>
                <span>{option.label}</span>
                <span className="option-check">{selected.includes(option.key) ? '●' : ''}</span>
              </button>
            ))}
          </div>
          {error && <div className="inline-error">{error}</div>}
        </article>
        <aside className="panel question-nav">
          <h3>Навигация</h3>
          <div className="question-dots">
            {questions.map((item, index) => (
              <button
                key={item.id}
                className={`${index === current ? 'current' : ''} ${answers[String(item.id)]?.length ? 'answered' : ''}`}
                onClick={() => setCurrent(index)}
              >
                {index + 1}
              </button>
            ))}
          </div>
          <div className="nav-buttons">
            <button className="ghost-button" disabled={current === 0} onClick={() => setCurrent((v) => v - 1)}>
              Назад
            </button>
            {current < questions.length - 1 ? (
              <button className="primary-button" onClick={() => setCurrent((v) => v + 1)}>
                Дальше <span>→</span>
              </button>
            ) : (
              <button className="primary-button" onClick={submit} disabled={busy}>
                {busy ? 'Проверяем…' : 'Завершить'}
              </button>
            )}
          </div>
        </aside>
      </div>
    </div>
  )
}
