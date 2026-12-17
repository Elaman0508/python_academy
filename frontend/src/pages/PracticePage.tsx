import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import SubmissionBadge from '../components/SubmissionBadge'
import type { PracticeOverview } from '../types'

export default function PracticePage() {
  const [data, setData] = useState<PracticeOverview | null>(null)
  const [error, setError] = useState('')
  const { lang } = useApp()

  useEffect(() => {
    api.practice().then(setData).catch((err) => setError(err.message))
  }, [lang])

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const { summary } = data
  return (
    <div className="page practice-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Практика</h1>
          <p>
            Задания по каждой теме. Прочитайте условие, напишите код у себя (в IDLE, PyCharm или
            онлайн-редакторе), вставьте решение и отправьте учителю. Учитель проверит, поставит оценку
            и напишет комментарий.
          </p>
        </div>
      </section>

      <div className="kpi-grid compact">
        <div className="kpi-card accent-teal"><span>Принято</span><strong>{summary.accepted}</strong><small>из {summary.total} заданий</small></div>
        <div className="kpi-card accent-violet"><span>На проверке</span><strong>{summary.submitted}</strong><small>ждут учителя</small></div>
        <div className="kpi-card accent-rose"><span>На доработку</span><strong>{summary.returned}</strong><small>нужно исправить</small></div>
        <div className="kpi-card accent-amber"><span>Награда</span><strong>до +{data.xp['5']}</strong><small>XP за «5»</small></div>
      </div>

      {data.stages.map((stage) => (
        <section key={stage.order} className={`panel practice-stage${stage.unlocked ? '' : ' locked'}`}>
          <div className="panel-head">
            <div>
              <span className="eyebrow">Этап {String(stage.order).padStart(2, '0')}</span>
              <h2>{stage.title}</h2>
            </div>
            {!stage.unlocked && <span className="muted small">Откроется после сдачи предыдущего этапа</span>}
          </div>
          <div className="practice-list">
            {stage.tasks.map((task) => (
              <Link key={task.id} to={`/practice/${task.id}`} className={`practice-item${task.is_project ? ' project' : ''}`}>
                <span className="ticket-number">{task.is_project ? 'Мини-проект' : `Задание ${task.order}`}</span>
                <strong>{task.title}</strong>
                <p>{task.description}</p>
                <SubmissionBadge submission={task.submission} />
              </Link>
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}
