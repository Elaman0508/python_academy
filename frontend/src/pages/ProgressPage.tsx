import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../api'
import AchievementGrid from '../components/AchievementGrid'
import WeakTopicsPanel from '../components/WeakTopicsPanel'
import StreakCard from '../components/StreakCard'
import { useApp } from '../App'
import type { ProgressResponse, WeakTopic } from '../types'
import { dateLocale } from '../i18n'

export default function ProgressPage() {
  const [data, setData] = useState<ProgressResponse | null>(null)
  const [error, setError] = useState('')
  const navigate = useNavigate()
  const { user } = useApp()

  useEffect(() => {
    api.progress().then(setData).catch((err) => setError(err.message))
  }, [])

  const retryTopic = async (topic: WeakTopic) => {
    try {
      await api.retry(topic.stage_slug, topic.topic)
      navigate(`/stage/${topic.stage_slug}/test`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось начать тренировку')
    }
  }

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const { stats, stages, recent, gamification, weak_topics } = data
  const chartData = stages
    .filter((stage) => stage.best !== null)
    .map((stage) => ({ name: `${stage.order}`, score: stage.best }))

  return (
    <div className="page progress-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Мой прогресс</h1>
          <p>Вся статистика обучения в одном месте.</p>
        </div>
        <button className="primary-button" onClick={() => navigate('/')}>
          К карте этапов <span>→</span>
        </button>
      </section>

      <div className="kpi-grid compact">
        <div className="kpi-card accent-violet">
          <span>Общий прогресс</span>
          <strong>{stats.percent}%</strong>
          <small>{`${stats.passed} из ${stats.total} этапов`}</small>
        </div>
        <div className="kpi-card accent-teal">
          <span>Средний балл</span>
          <strong>{stats.average || '—'}</strong>
          <small>по лучшим попыткам</small>
        </div>
        <div className="kpi-card accent-blue">
          <span>Попыток</span>
          <strong>{stats.attempts}</strong>
          <small>всего тестов</small>
        </div>
        <div className="kpi-card accent-amber">
          <span>Банк вопросов</span>
          <strong>{stats.bank_total}</strong>
          <small>уникальных заданий</small>
        </div>
        <div className="kpi-card accent-violet">
          <span>Ранг · XP</span>
          <strong>{gamification.rank.title}</strong>
          <small>{gamification.xp} XP</small>
        </div>
        <div className="kpi-card accent-rose">
          <span>Серия</span>
          <strong>{gamification.streak}</strong>
          <small>дней подряд</small>
        </div>
      </div>

      {user.is_authenticated && <StreakCard gamification={gamification} />}

      <Link to="/certificate" className={`panel certificate-banner${stats.passed >= stats.total ? ' ready' : ''}`}>
        <strong>{stats.passed >= stats.total ? 'Сертификат готов — скачайте PDF' : 'Сертификат об окончании курса'}</strong>
        <span className="muted">
          {stats.passed >= stats.total ? 'Поздравляем с окончанием курса!' : `Откроется после всех этапов: сдано ${stats.passed} из ${stats.total}`}
        </span>
      </Link>

      {gamification.badges.length > 0 && (
        <section className="panel badge-panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">Достижения</span>
              <h2>Достижения</h2>
            </div>
            <span className="muted">
              {`${gamification.badges.filter((badge) => badge.earned).length} из ${gamification.badges.length}`}
            </span>
          </div>
          <AchievementGrid badges={gamification.badges} />
        </section>
      )}

      <WeakTopicsPanel
        topics={weak_topics}
        title="Темы, которые стоит повторить"
        hint="кнопка запускает тренировку без XP"
        onRetry={retryTopic}
      />

      <div className="analytics-grid">
        <section className="panel chart-panel wide">
          <div className="panel-head">
            <div>
              <span className="eyebrow">Динамика</span>
              <h2>Лучший балл по этапам</h2>
            </div>
            <span className="muted">0–100%</span>
          </div>
          <div className="chart-body">
            {chartData.length ? (
              <ResponsiveContainer width="100%" height={280}>
                <AreaChart data={chartData} margin={{ top: 10, right: 12, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="studentFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#8b7cff" stopOpacity={0.5} />
                      <stop offset="100%" stopColor="#8b7cff" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="rgba(255,255,255,.06)" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: '#8b93ab' }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 100]} tick={{ fill: '#8b93ab' }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Area
                    type="monotone"
                    dataKey="score"
                    stroke="#8b7cff"
                    strokeWidth={3}
                    fill="url(#studentFill)"
                    dot={{ fill: '#8b7cff', strokeWidth: 0, r: 4 }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-chart">Пройдите первый тест, чтобы увидеть динамику.</div>
            )}
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">История</span>
              <h2>Последние попытки</h2>
            </div>
          </div>
          <div className="table-wrap">
            <table className="data-table compact-table">
              <thead>
                <tr>
                  <th>Этап</th>
                  <th>Балл</th>
                  <th>Время</th>
                  <th>Дата</th>
                </tr>
              </thead>
              <tbody>
                {recent.map((item) => (
                  <tr key={item.id}>
                    <td>
                      {item.stage}
                      {item.is_practice && <span className="table-tag">тренировка</span>}
                    </td>
                    <td>
                      <span className={`score-badge ${item.passed ? 'ok' : 'bad'}`}>{item.score}%</span>
                    </td>
                    <td>{item.duration || '—'}</td>
                    <td className="muted">{new Date(item.created_at).toLocaleDateString(dateLocale())}</td>
                  </tr>
                ))}
                {!recent.length && (
                  <tr>
                    <td colSpan={4} className="muted center">Пока нет попыток</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section className="panel stage-progress-panel">
        <div className="panel-head">
          <div>
            <span className="eyebrow">Этапы</span>
            <h2>Статус прохождения</h2>
          </div>
        </div>
        <div className="stage-progress-list">
          {stages.map((stage) => (
            <button
              key={stage.slug}
              className="stage-progress-item"
              onClick={() => navigate(`/stage/${stage.slug}`)}
            >
              <span className="stage-order">{String(stage.order).padStart(2, '0')}</span>
              <span className="stage-name">{stage.title}</span>
              <span className="stage-bar">
                <i style={{ width: `${stage.best || 0}%` }} />
              </span>
              <strong>{stage.best !== null ? `${stage.best}%` : '—'}</strong>
            </button>
          ))}
        </div>
      </section>
    </div>
  )
}

const tooltipStyle = {
  background: '#111728',
  border: '1px solid rgba(255,255,255,.1)',
  borderRadius: 12,
  color: '#fff',
  fontSize: 12,
}
