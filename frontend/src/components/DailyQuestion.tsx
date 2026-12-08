import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import type { DailyResponse } from '../types'

export default function DailyQuestion() {
  const { user, refresh } = useApp()
  const [data, setData] = useState<DailyResponse | null>(null)
  const [selected, setSelected] = useState<string[]>([])
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.daily().then(setData).catch(() => setData(null))
  }, [])

  if (!data) return null

  const { question, answer } = data
  const multi = question.kind === 'multiple'
  const shown = answer ? answer.selected : selected

  const choose = (key: string) => {
    if (answer) return
    setSelected((current) =>
      multi ? (current.includes(key) ? current.filter((k) => k !== key) : [...current, key]) : [key],
    )
  }

  const send = async () => {
    setSending(true)
    setError('')
    try {
      setData(await api.answerDaily(selected))
      await refresh()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setSending(false)
    }
  }

  const optionClass = (key: string) => {
    if (!answer) return selected.includes(key) ? ' selected' : ''
    if (question.correct?.includes(key)) return ' correct'
    if (answer.selected.includes(key)) return ' wrong'
    return ''
  }

  return (
    <section className={`panel daily-card${answer ? (answer.is_correct ? ' solved' : ' missed') : ''}`}>
      <div className="daily-head">
        <div>
          <span className="eyebrow">Вопрос дня · {data.stage}</span>
          <h2>{question.text}</h2>
        </div>
        <span className="daily-reward">
          {answer ? `+${answer.xp} XP` : `+${data.xp.correct} XP`}
        </span>
      </div>
      {question.code && <pre className="question-code">{question.code}</pre>}
      {multi && !answer && <p className="muted small">Можно выбрать несколько ответов.</p>}
      <div className="options daily-options">
        {question.options.map((option) => (
          <button
            key={option.key}
            className={`option${optionClass(option.key)}`}
            onClick={() => choose(option.key)}
            disabled={!!answer || !user.is_authenticated}
          >
            <span className="option-key">{option.key.toUpperCase()}</span>
            <span>{option.label}</span>
            <span className="option-check">{shown.includes(option.key) ? '●' : ''}</span>
          </button>
        ))}
      </div>
      {answer ? (
        <div className="daily-result">
          <strong>{answer.is_correct ? 'Верно! Отличное начало дня.' : 'Не угадали — зато теперь знаете.'}</strong>
          {question.explanation && <p className="explanation">{question.explanation}</p>}
          <small className="muted">
            Сегодня ответили {data.stats.answers} чел. · правильно {data.stats.correct_percent}%. Новый вопрос — завтра.
          </small>
        </div>
      ) : user.is_authenticated ? (
        <div className="daily-actions">
          <button className="primary-button" onClick={send} disabled={!selected.length || sending}>
            {sending ? 'Проверяем…' : 'Ответить'}
          </button>
          <small className="muted">
            Одна попытка в день. Верно: +{data.xp.correct} XP, неверно: +{data.xp.wrong} XP. Ответ сохраняет серию дней.
          </small>
        </div>
      ) : (
        <p className="muted">
          <Link to="/login">Войдите</Link> или <Link to="/register">зарегистрируйтесь</Link>, чтобы ответить и получить XP.
        </p>
      )}
      {error && <div className="inline-error">{error}</div>}
    </section>
  )
}
