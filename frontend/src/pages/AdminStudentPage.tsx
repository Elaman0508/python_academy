import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Cell, Pie, PieChart, ResponsiveContainer } from 'recharts'
import { api } from '../api'
import Avatar from '../components/Avatar'
import WeakTopicsPanel from '../components/WeakTopicsPanel'
import type { AdminStudentResponse } from '../types'
import { dateLocale, t } from '../i18n'

export default function AdminStudentPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState<AdminStudentResponse | null>(null)
  const [error, setError] = useState('')
  const [tempPassword, setTempPassword] = useState('')
  const [resetError, setResetError] = useState('')
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    api.adminStudent(Number(id)).then(setData).catch((err) => setError(err.message))
  }, [id])

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const { student, stages, results, weak_topics } = data

  const resetPassword = async () => {
    if (!window.confirm(t(`Сбросить пароль ученику @${student.username}? Старый пароль перестанет работать.`))) return
    setResetError('')
    setCopied(false)
    try {
      const result = await api.resetStudentPassword(Number(id))
      setTempPassword(result.password)
    } catch (err) {
      setResetError((err as Error).message)
    }
  }

  const copyPassword = async () => {
    await navigator.clipboard.writeText(tempPassword)
    setCopied(true)
  }
  const chartData = [
    { name: 'Пройдено', value: student.passed_count },
    { name: 'Осталось', value: Math.max(stages.length - student.passed_count, 0) },
  ]

  return (
    <div className="page admin-student-page">
      <button className="back-link" onClick={() => navigate('/admin')}>
        ← Аналитика
      </button>

      <section className="student-hero panel">
        <div className="student-identity">
          <Avatar name={student.display_name} url={student.avatar_url} size="huge" />
          <div>
            <span className="eyebrow">Профиль студента</span>
            <h1>{student.display_name}</h1>
            <p>@{student.username} · {student.email || 'email не указан'}</p>
            <span className={`status-pill ${student.status}`}>{student.status_label}</span>
            <div className="reset-box">
              <button className="ghost-button small" onClick={resetPassword}>Сбросить пароль</button>
              {tempPassword && (
                <div className="temp-password">
                  Новый временный пароль: <code>{tempPassword}</code>
                  <button className="ghost-button small" onClick={copyPassword}>{copied ? 'Скопировано' : 'Копировать'}</button>
                  <small className="muted">Передайте его ученику — он сможет сменить его в «Сменить пароль». Пароль показывается только сейчас.</small>
                </div>
              )}
              {resetError && <div className="inline-error">{resetError}</div>}
            </div>
          </div>
        </div>
        <div className="student-ring">
          <ResponsiveContainer width={180} height={180}>
            <PieChart>
              <Pie
                data={chartData}
                dataKey="value"
                innerRadius={62}
                outerRadius={82}
                startAngle={90}
                endAngle={-270}
                stroke="none"
              >
                <Cell fill="#8b7cff" />
                <Cell fill="rgba(255,255,255,.08)" />
              </Pie>
            </PieChart>
          </ResponsiveContainer>
          <div className="result-score">
            <strong>{student.percent}%</strong>
            <span>прогресс</span>
          </div>
        </div>
        <div className="student-summary">
          <div><strong>{student.passed_count}/{stages.length}</strong><span>этапов сдано</span></div>
          <div><strong>{student.average || '—'}</strong><span>средний балл</span></div>
          <div><strong>{student.attempts}</strong><span>попыток</span></div>
          <div><strong>{student.passed_attempts}</strong><span>успешных</span></div>
        </div>
      </section>

      <div className="analytics-grid">
        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">Этапы</span>
              <h2>Статус по программе</h2>
            </div>
          </div>
          <div className="stage-progress-list">
            {stages.map((stage) => (
              <div key={stage.slug} className="stage-progress-item static">
                <span className="stage-order">{String(stage.order).padStart(2, '0')}</span>
                <span className="stage-name">{stage.title}</span>
                <span className="stage-bar">
                  <i style={{ width: `${stage.best || 0}%` }} />
                </span>
                <strong>{stage.best !== null ? `${stage.best}%` : '—'}</strong>
                <span className="attempt-count">{stage.attempts} поп.</span>
              </div>
            ))}
          </div>
        </section>

        <WeakTopicsPanel
          topics={weak_topics}
          title="Слабые темы студента"
          hint="по всем сохраненным ответам"
        />

        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">История</span>
              <h2>Все попытки</h2>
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
                {results.map((item) => (
                  <tr key={item.id}>
                    <td>
                      {item.stage}
                      {item.is_practice && <span className="table-tag">тренировка</span>}
                    </td>
                    <td><span className={`score-badge ${item.passed ? 'ok' : 'bad'}`}>{item.score}%</span></td>
                    <td>{item.duration || '—'}</td>
                    <td className="muted">{new Date(item.created_at).toLocaleDateString(dateLocale())}</td>
                  </tr>
                ))}
                {!results.length && (
                  <tr><td colSpan={4} className="muted center">Попыток пока нет</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  )
}
