import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import type { Attempt, SubmitResponse } from '../types'

const kindLabels: Record<string, string> = {
  single: 'Один ответ',
  multiple: 'Несколько ответов',
  output: 'Что выведет код?',
  debug: 'Найди ошибку',
}

export default function TestPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const [attempt, setAttempt] = useState<Attempt | null>(null)
  const [answers, setAnswers] = useState<Record<string, string[]>>({})
  const [current, setCurrent] = useState(0)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    api.attempt(slug)
      .then((data) => {
        if (data.attempt) setAttempt(data.attempt)
        else navigate(`/stage/${slug}/result`, { replace: true })
      })
      .catch((err) => setError(err.message))
  }, [slug, navigate])

  useEffect(() => {
    const timer = window.setInterval(() => setSeconds((value) => value + 1), 1000)
    return () => window.clearInterval(timer)
  }, [])

  const question = attempt?.questions[current]
  const answeredCount = useMemo(
    () => Object.values(answers).filter((value) => value.length > 0).length,
    [answers],
  )

  const choose = (questionId: number, key: string) => {
    setAnswers((state) => {
      const existing = state[String(questionId)] || []
      const multi = question?.kind === 'multiple'
      const next = multi
        ? existing.includes(key)
          ? existing.filter((item) => item !== key)
          : [...existing, key]
        : [key]
      return { ...state, [String(questionId)]: next }
    })
  }

  const submit = async () => {
    if (!attempt || answeredCount < attempt.questions.length) {
      setError('Ответьте на все вопросы перед отправкой.')
      return
    }
    setSubmitting(true)
    try {
      const result: SubmitResponse = await api.submit(slug, answers)
      sessionStorage.setItem(`stage-result-${slug}`, JSON.stringify(result))
      navigate(`/stage/${slug}/result`, { replace: true })
    } catch (err) {
      setError((err as Error).message)
      setSubmitting(false)
    }
  }

  if (error && !attempt) return <div className="error-state">{error}</div>
  if (!attempt || !question) return <div className="skeleton-page" />

  const minutes = String(Math.floor(seconds / 60)).padStart(2, '0')
  const restSeconds = String(seconds % 60).padStart(2, '0')
  const selected = answers[String(question.id)] || []

  return (
    <div className="page test-page">
      <div className="test-top">
        <div>
          <span className="eyebrow">{attempt.mode === 'practice' ? 'Тренировка' : 'Тест этапа'}</span>
          <h1>{attempt.title}</h1>
          {attempt.topic && <span className="muted">Тема: {attempt.topic}</span>}
        </div>
        <div className="test-status">
          <span className="timer">⏱ {minutes}:{restSeconds}</span>
          <span className="counter">{answeredCount}/{attempt.questions.length} отвечено</span>
        </div>
      </div>

      <div className="progress-track">
        <span style={{ width: `${(answeredCount / attempt.questions.length) * 100}%` }} />
      </div>

      <div className="test-layout">
        <article className="panel question-card">
          <div className="question-head">
            <span className="question-index">Вопрос {current + 1}</span>
            <span className="kind-pill">{kindLabels[question.kind] || question.kind}</span>
          </div>
          <h2>{question.text}</h2>
          {question.code && <pre className="question-code">{question.code}</pre>}
          <div className="options">
            {question.options.map((option) => (
              <button
                key={option.key}
                className={`option${selected.includes(option.key) ? ' selected' : ''}`}
                onClick={() => choose(question.id, option.key)}
              >
                <span className="option-key">{option.key.toUpperCase()}</span>
                <span>{option.label}</span>
                <span className="option-check">
                  {selected.includes(option.key) ? (question.kind === 'multiple' ? '✓' : '●') : ''}
                </span>
              </button>
            ))}
          </div>
          {error && <div className="inline-error">{error}</div>}
        </article>

        <aside className="panel question-nav">
          <h3>Навигация</h3>
          <div className="question-dots">
            {attempt.questions.map((item, index) => (
              <button
                key={item.id}
                className={`${index === current ? 'current' : ''} ${
                  answers[String(item.id)]?.length ? 'answered' : ''
                }`}
                onClick={() => setCurrent(index)}
              >
                {index + 1}
              </button>
            ))}
          </div>
          <div className="nav-buttons">
            <button
              className="ghost-button"
              disabled={current === 0}
              onClick={() => setCurrent((value) => value - 1)}
            >
              Назад
            </button>
            {current < attempt.questions.length - 1 ? (
              <button className="primary-button" onClick={() => setCurrent((value) => value + 1)}>
                Дальше <span>→</span>
              </button>
            ) : (
              <button className="primary-button" onClick={submit} disabled={submitting}>
                {submitting ? 'Проверяем…' : 'Завершить тест'}
              </button>
            )}
          </div>
          <p className="hint small">
            Для сдачи нужно не менее {attempt.pass_percent}% правильных ответов.
          </p>
        </aside>
      </div>
    </div>
  )
}
