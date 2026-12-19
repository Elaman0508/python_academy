import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../api'
import Avatar from '../components/Avatar'
import WeakTopicsPanel from '../components/WeakTopicsPanel'
import type { AdminAnalytics } from '../types'
import { dateLocale } from '../i18n'

const statusOptions = [
  { value: '', label: 'Все статусы' },
  { value: 'new', label: 'Новички' },
  { value: 'active', label: 'Учатся' },
  { value: 'stalled', label: 'Застряли' },
  { value: 'completed', label: 'Завершили' },
]

export default function AdminPage() {
  const [data, setData] = useState<AdminAnalytics | null>(null)
  const [error, setError] = useState('')
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  useEffect(() => {
    setLoading(true)
    api.adminAnalytics({ q, status })
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [q, status])

  const filterParams = useMemo(() => ({ q, status }), [q, status])

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const kpis = data.kpis
  const formatSeconds = (value: number) => `${Math.floor(value / 60)}:${String(value % 60).padStart(2, '0')}`
  const cards = [
    { label: 'Студентов', value: kpis.students, hint: `+${kpis.new_week} за неделю`, tone: 'violet' },
    { label: 'Активных', value: kpis.active, hint: `${kpis.new} новичков`, tone: 'teal' },
    { label: 'Средний прогресс', value: `${kpis.avg_progress}%`, hint: `${kpis.completed} завершили`, tone: 'blue' },
    { label: 'Проходимость', value: `${kpis.pass_rate}%`, hint: `${kpis.attempts} попыток`, tone: 'amber' },
    { label: 'Средний балл', value: kpis.average_score, hint: 'по всем попыткам', tone: 'rose' },
    { label: 'Среднее время', value: formatSeconds(kpis.average_duration), hint: 'мин:сек на попытку', tone: 'slate' },
    { label: 'Этапов', value: kpis.stages, hint: 'в программе', tone: 'slate' },
  ]

  return (
    <div className={`page admin-page${loading ? ' is-loading' : ''}`}>
      <section className="section-head no-eyebrow admin-head">
        <div>
          <h1>Аналитика обучения</h1>
          <p>Полная картина по студентам, этапам и попыткам.</p>
        </div>
        <a className="primary-button" href={api.exportUrl(filterParams)}>
          Экспорт CSV <span>↗</span>
        </a>
      </section>

      <div className="kpi-grid">
        {cards.map((card) => (
          <div key={card.label} className={`kpi-card accent-${card.tone}`}>
            <span>{card.label}</span>
            <strong>{card.value}</strong>
            <small>{card.hint}</small>
          </div>
        ))}
      </div>

      <div className="analytics-grid">
        <section className="panel chart-panel wide">
          <div className="panel-head">
            <div>
              <span className="eyebrow">Активность</span>
              <h2>Попытки за 7 дней</h2>
            </div>
            <span className="legend-dot violet" />
          </div>
          <div className="chart-body">
            <ResponsiveContainer width="100%" height={280}>
              <AreaChart data={data.activity} margin={{ top: 10, right: 12, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#8b7cff" stopOpacity={0.55} />
                    <stop offset="100%" stopColor="#8b7cff" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="rgba(255,255,255,.06)" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: '#8b93ab' }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fill: '#8b93ab' }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tooltipStyle} />
                <Area
                  type="monotone"
                  dataKey="count"
                  name="Попыток"
                  stroke="#8b7cff"
                  strokeWidth={3}
                  fill="url(#activityFill)"
                  dot={{ fill: '#8b7cff', strokeWidth: 0, r: 4 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="panel chart-panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">Качество</span>
              <h2>Распределение баллов</h2>
            </div>
          </div>
          <div className="chart-body">
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={data.scores} margin={{ top: 10, right: 12, left: -20, bottom: 0 }}>
                <CartesianGrid stroke="rgba(255,255,255,.06)" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: '#8b93ab' }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fill: '#8b93ab' }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tooltipStyle} cursor={{ fill: 'rgba(255,255,255,.03)' }} />
                <Bar dataKey="count" name="Попыток" radius={[8, 8, 0, 0]}>
                  {data.scores.map((item, index) => (
                    <Cell key={item.label} fill={index < 2 ? '#45e0b0' : index === 2 ? '#f5c86b' : '#ff7a90'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      <div className="analytics-grid">
        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">Воронка</span>
              <h2>Прохождение этапов</h2>
            </div>
            <span className="muted">покрытие студентов</span>
          </div>
          <div className="funnel-list">
            {data.stages.map((stage) => (
              <div key={stage.order} className="funnel-row">
                <span className="funnel-label">
                  <b>{String(stage.order).padStart(2, '0')}</b>
                  {stage.title}
                </span>
                <span className="funnel-bar">
                  <i style={{ width: `${stage.coverage}%` }} />
                </span>
                <strong>{stage.coverage}%</strong>
              </div>
            ))}
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">Лидеры</span>
              <h2>Топ студентов</h2>
            </div>
          </div>
          <div className="leader-list">
            {data.top.map((student, index) => (
              <button
                key={student.id}
                className="leader-row"
                onClick={() => navigate(`/admin/student/${student.id}`)}
              >
                <span className="rank">{index + 1}</span>
                <Avatar name={student.display_name} url={student.avatar_url} size="small" />
                <span className="leader-name">
                  <strong>{student.display_name}</strong>
                  <small>@{student.username}</small>
                </span>
                <span className="leader-score">{student.percent}%</span>
              </button>
            ))}
            {!data.top.length && <p className="muted center">Нет данных</p>}
          </div>
        </section>
      </div>

      <WeakTopicsPanel
        topics={data.weak_topics}
        title="Слабые темы по всем студентам"
        hint="топ-5 по доле верных ответов"
      />

      <section className="panel">
        <div className="panel-head">
          <div>
            <span className="eyebrow">Качество контента</span>
            <h2>Самые сложные вопросы</h2>
          </div>
          <span className="muted">меньше 60% верных, от 5 ответов</span>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Вопрос</th>
                <th>Этап</th>
                <th>Попыток</th>
                <th>Верно</th>
                <th>Процент</th>
              </tr>
            </thead>
            <tbody>
              {data.hard_questions.map((item) => (
                <tr key={item.question_id}>
                  <td className="question-cell">{item.text}</td>
                  <td>{item.stage}</td>
                  <td>{item.attempts}</td>
                  <td>{item.correct}</td>
                  <td>
                    <span className={`score-badge ${item.correct_rate >= 80 ? 'ok' : 'bad'}`}>
                      {item.correct_rate}%
                    </span>
                  </td>
                </tr>
              ))}
              {!data.hard_questions.length && (
                <tr><td colSpan={5} className="muted center">Сложных вопросов нет</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div>
            <span className="eyebrow">Журнал</span>
            <h2>Последние попытки</h2>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                  <th>Студент</th>
                  <th>Этап</th>
                  <th>Балл</th>
                  <th>Результат</th>
                  <th>Время</th>
                  <th>Дата</th>
                </tr>
              </thead>
              <tbody>
                {data.recent.map((item) => (
                  <tr key={item.id}>
                    <td><strong>@{item.username}</strong></td>
                    <td>{item.stage}</td>
                    <td><span className={`score-badge ${item.passed ? 'ok' : 'bad'}`}>{item.score}%</span></td>
                    <td>
                      {item.passed ? 'Сдано' : 'Не сдано'}
                      {item.is_practice && <span className="table-tag">тренировка</span>}
                    </td>
                    <td>{item.duration || '—'}</td>
                    <td className="muted">{new Date(item.created_at).toLocaleString(dateLocale())}</td>
                  </tr>
                ))}
                {!data.recent.length && (
                  <tr><td colSpan={6} className="muted center">Попыток пока нет</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel students-panel">
        <div className="panel-head students-head">
          <div>
            <span className="eyebrow">Список</span>
            <h2>Студенты</h2>
          </div>
          <div className="filters">
            <input
              className="search-input"
              placeholder="Имя, email или логин"
              value={q}
              onChange={(event) => setQ(event.target.value)}
            />
            <select value={status} onChange={(event) => setStatus(event.target.value)}>
              {statusOptions.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Студент</th>
                <th>Статус</th>
                <th>Прогресс</th>
                <th>Средний балл</th>
                <th>Попыток</th>
                <th>Последняя активность</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data.students.map((student) => (
                <tr key={student.id}>
                  <td>
                    <div className="student-cell">
                      <Avatar name={student.display_name} url={student.avatar_url} size="small" />
                      <span>
                        <strong>{student.display_name}</strong>
                        <small>{student.email || `@${student.username}`}</small>
                      </span>
                    </div>
                  </td>
                  <td><span className={`status-pill ${student.status}`}>{student.status_label}</span></td>
                  <td>
                    <div className="cell-progress">
                      <span className="bar"><i style={{ width: `${student.percent}%` }} /></span>
                      <b>{student.percent}%</b>
                    </div>
                  </td>
                  <td>{student.average || '—'}</td>
                  <td>{student.attempts}</td>
                  <td className="muted">
                    {student.last_attempt
                      ? new Date(student.last_attempt.created_at).toLocaleDateString(dateLocale())
                      : '—'}
                  </td>
                  <td>
                    <button
                      className="table-button"
                      onClick={() => navigate(`/admin/student/${student.id}`)}
                    >
                      Открыть →
                    </button>
                  </td>
                </tr>
              ))}
              {!data.students.length && (
                <tr><td colSpan={7} className="muted center">Студенты не найдены</td></tr>
              )}
            </tbody>
          </table>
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
