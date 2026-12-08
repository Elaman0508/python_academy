import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Cell, Pie, PieChart, ResponsiveContainer } from 'recharts'
import { api } from '../api'
import type { SubmitResponse } from '../types'

export default function ResultPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const [result, setResult] = useState<SubmitResponse | null>(null)
  const [restarting, setRestarting] = useState(false)
  const [restartError, setRestartError] = useState('')

  // A new attempt must be started on the server; the old one is finished.
  const restart = async () => {
    setRestarting(true)
    setRestartError('')
    try {
      await api.start(slug)
      navigate(`/stage/${slug}/test`)
    } catch (err) {
      setRestartError((err as Error).message)
      setRestarting(false)
    }
  }

  useEffect(() => {
    const raw = sessionStorage.getItem(`stage-result-${slug}`)
    if (!raw) {
      navigate(`/stage/${slug}`, { replace: true })
      return
    }
    setResult(JSON.parse(raw) as SubmitResponse)
  }, [slug, navigate])

  if (!result) return <div className="skeleton-page" />

  const { score, correct, total, passed, details } = result.result
  const chartData = [
    { name: 'Верно', value: correct },
    { name: 'Неверно', value: total - correct },
  ]

  return (
    <div className="page result-page">
      <section className={`result-hero ${passed ? 'success' : 'failed'}`}>
        <div className="result-ring-wrap">
          <ResponsiveContainer width={220} height={220}>
            <PieChart>
              <Pie
                data={chartData}
                dataKey="value"
                innerRadius={78}
                outerRadius={102}
                startAngle={90}
                endAngle={-270}
                stroke="none"
              >
                <Cell fill={passed ? '#45e0b0' : '#ff7a90'} />
                <Cell fill="rgba(255,255,255,.08)" />
              </Pie>
            </PieChart>
          </ResponsiveContainer>
          <div className="result-score">
            <strong>{score}%</strong>
            <span>{passed ? 'этап сдан' : 'порог не взят'}</span>
          </div>
        </div>
        <div className="result-copy">
          <span className="eyebrow">Результат теста</span>
          <h1>{passed ? 'Отличная работа!' : 'Почти получилось'}</h1>
          <p>
            Правильных ответов: <strong>{correct} из {total}</strong>.
            {result.result.is_practice
              ? ' Это тренировка: результат не влияет на прогресс и XP.'
              : passed
                ? ' Следующий этап открыт, можно двигаться дальше.'
                : ' Вернитесь к теории или пройдите тест ещё раз.'}
          </p>
          {result.result.is_practice && <span className="practice-badge">Тренировка</span>}
          <div className="result-xp">
            <span className="xp-badge">Время: {result.result.duration || '—'}</span>
            <span className="xp-badge">+{result.earned_xp} XP</span>
            <span className="level-badge">
              Ур. {result.gamification.level} · {result.gamification.level_name}
            </span>
            <span className="xp-badge">{result.gamification.xp} XP всего</span>
          </div>
          <div className="hero-actions">
            {result.next && (
              <button className="primary-button" onClick={() => navigate(`/stage/${result.next!.slug}`)}>
                Следующий этап <span>→</span>
              </button>
            )}
            <button className="ghost-button" onClick={restart} disabled={restarting}>
              {restarting ? 'Готовим вопросы…' : 'Пройти ещё раз'}
            </button>
            <button className="ghost-button" onClick={() => navigate('/progress')}>
              Мой прогресс
            </button>
          </div>
          {restartError && <div className="inline-error">{restartError}</div>}
        </div>
      </section>

      <section className="section-head">
        <div>
          <span className="eyebrow">Разбор</span>
          <h2>Ваши ответы</h2>
        </div>
        <p>Красным отмечены ошибки — рядом показан правильный ответ.</p>
      </section>

      <div className="review-list">
        {details.map((item, index) => (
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
              <div>
                <small>Ваш ответ</small>
                <strong>
                  {item.selected?.length
                    ? item.options
                        .filter((option) => item.selected?.includes(option.key))
                        .map((option) => `${option.key.toUpperCase()}. ${option.label}`)
                        .join('; ')
                    : '—'}
                </strong>
              </div>
              {!item.is_correct && (
                <div>
                  <small>Правильный ответ</small>
                  <strong>
                    {item.options
                      .filter((option) => item.correct?.includes(option.key))
                      .map((option) => `${option.key.toUpperCase()}. ${option.label}`)
                      .join('; ')}
                  </strong>
                </div>
              )}
            </div>
            {item.explanation && <p className="explanation">{item.explanation}</p>}
            <Link
              className="report-link"
              to={`/support?category=content&from=${encodeURIComponent(`/stage/${slug}/result#q${item.id}`)}&text=${encodeURIComponent(`Вопрос №${item.id} (этап ${slug}): «${item.text.slice(0, 120)}»\n\nЧто не так: `)}`}
            >
              Сообщить об ошибке в вопросе
            </Link>
          </article>
        ))}
      </div>
    </div>
  )
}
