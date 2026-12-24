import { useEffect, useState } from 'react'
import AutoCheckReport from '../components/AutoCheck'
import { checkCode } from '../autocheck/runner'
import { Link, useSearchParams } from 'react-router-dom'
import RunPython from '../components/RunPython'
import { api } from '../api'
import { useApp } from '../App'
import Avatar from '../components/Avatar'
import SubmissionBadge from '../components/SubmissionBadge'
import type { AdminPracticeItem, AdminPracticeResponse, AdminProjectsResponse, CheckResult, FinalProject } from '../types'
import { dateLocale } from '../i18n'

const tabs = [
  ['submitted', 'На проверке'],
  ['returned', 'На доработке'],
  ['accepted', 'Принятые'],
] as const

function ReviewCard({ item, onDone }: { item: AdminPracticeItem; onDone: () => void }) {
  const [comment, setComment] = useState(item.teacher_comment)
  const maxGrade = item.task.max_grade ?? 5
  const [grade, setGrade] = useState<number>(Math.min(item.grade ?? 5, maxGrade))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [showAnswer, setShowAnswer] = useState(false)
  const { lang } = useApp()
  const [check, setCheck] = useState<CheckResult | null>(null)

  // The check runs in the teacher's own browser, so its result can be trusted.
  useEffect(() => {
    let alive = true
    if (item.code) checkCode(item.code, item.task.checks ?? {}, lang).then((result) => { if (alive) setCheck(result) })
    return () => { alive = false }
  }, [item.code, item.task.checks, lang])

  const save = async (status: 'accepted' | 'returned') => {
    setBusy(true)
    setError('')
    try {
      await api.gradePractice(item.id, { status, grade: status === 'accepted' ? grade : undefined, teacher_comment: comment })
      onDone()
    } catch (err) {
      setError((err as Error).message)
      setBusy(false)
    }
  }

  return (
    <article className="panel review-card">
      <div className="review-card-head">
        <Avatar name={item.student.display_name} url={item.student.avatar_url} size="small" />
        <div>
          <Link to={`/admin/student/${item.student.id}`}><strong>{item.student.display_name}</strong></Link>
          <small className="muted"> @{item.student.username} · {new Date(item.submitted_at).toLocaleString(dateLocale())} · отправка {item.attempts}</small>
        </div>
        <SubmissionBadge submission={item} />
      </div>
      <h3>Этап {item.stage.order} · {item.task.title}</h3>
      <p className="muted">{item.task.description}</p>
      <pre className="question-code">{item.code}</pre>
      {check ? <AutoCheckReport result={check} compact /> : <p className="muted small">Автопроверка выполняется…</p>}
      {item.hint_used && <p className="hint-flag">💡 Ученик открыл подсказку — оценка не выше 4.</p>}
      {item.note && <p className="student-note">Ученик: «{item.note}»</p>}
      {item.task.answer && (
        <button className="ghost-button small" onClick={() => setShowAnswer((v) => !v)}>
          {showAnswer ? 'Скрыть эталон' : 'Показать эталонное решение'}
        </button>
      )}
      {showAnswer && <pre className="question-code reference">{item.task.answer}</pre>}
      <textarea
        className="grade-comment"
        value={comment}
        onChange={(event) => setComment(event.target.value)}
        placeholder="Комментарий ученику: что хорошо, что исправить"
        rows={3}
      />
      <div className="grade-row">
        <span className="muted small">Оценка:</span>
        {[5, 4, 3].map((value) => (
          <button key={value} className={`grade-button${grade === value ? ' active' : ''}`} onClick={() => setGrade(value)} disabled={value > maxGrade}>
            {value}
          </button>
        ))}
        <button className="primary-button small" disabled={busy} onClick={() => save('accepted')}>Принять</button>
        <button className="ghost-button small" disabled={busy} onClick={() => save('returned')}>Вернуть на доработку</button>
      </div>
      {error && <div className="inline-error">{error}</div>}
    </article>
  )
}

function ProjectReviewCard({ item, onDone }: { item: FinalProject; onDone: () => void }) {
  const [comment, setComment] = useState(item.teacher_comment ?? '')
  const [grade, setGrade] = useState<number>(item.grade ?? 5)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const save = async (status: 'accepted' | 'returned') => {
    setBusy(true)
    setError('')
    try {
      await api.gradeProject(item.id, { status, grade: status === 'accepted' ? grade : undefined, teacher_comment: comment })
      onDone()
    } catch (err) {
      setError((err as Error).message)
      setBusy(false)
    }
  }

  return (
    <article className="panel review-card">
      <div className="review-card-head">
        <Avatar name={item.author.display_name} url={item.author.avatar_url} size="small" />
        <div>
          <Link to={`/admin/student/${item.author.id}`}><strong>{item.author.display_name}</strong></Link>
          <small className="muted"> @{item.author.username} · {item.submitted_at ? new Date(item.submitted_at).toLocaleString(dateLocale()) : ''} · отправка {item.attempts}</small>
        </div>
        <span className={`sub-badge ${item.status}`}>{item.status === 'accepted' ? `Оценка ${item.grade}` : item.status_label}</span>
      </div>
      <h3 data-no-translate>{item.title}</h3>
      <p className="muted" data-no-translate>{item.description}</p>
      <pre className="question-code">{item.code}</pre>
      <RunPython code={item.code} sampleInput={item.sample_input} />
      <textarea className="grade-comment" value={comment} onChange={(event) => setComment(event.target.value)}
        placeholder="Комментарий ученику: что хорошо, что исправить" rows={3} />
      <div className="grade-row">
        <span className="muted small">Оценка:</span>
        {[5, 4, 3].map((value) => (
          <button key={value} className={`grade-button${grade === value ? ' active' : ''}`} onClick={() => setGrade(value)}>{value}</button>
        ))}
        <button className="primary-button small" disabled={busy} onClick={() => save('accepted')}>Принять в галерею</button>
        <button className="ghost-button small" disabled={busy} onClick={() => save('returned')}>Вернуть на доработку</button>
      </div>
      {error && <div className="inline-error">{error}</div>}
    </article>
  )
}

function ProjectsReview() {
  const { refresh } = useApp()
  const [status, setStatus] = useState('submitted')
  const [data, setData] = useState<AdminProjectsResponse | null>(null)
  const [error, setError] = useState('')
  const load = (next = status) => api.adminProjects(next).then(setData).catch((err) => setError(err.message))

  useEffect(() => {
    void load(status)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status])

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />
  return (
    <>
      <div className="tab-row">
        {tabs.map(([key, label]) => (
          <button key={key} className={`tab-button small${status === key ? ' active' : ''}`} onClick={() => setStatus(key)}>
            {label} · {data.counts[key]}
          </button>
        ))}
      </div>
      {data.items.length === 0 ? (
        <p className="panel muted">Здесь пока пусто.</p>
      ) : (
        <div className="review-queue">
          {data.items.map((item) => (
            <ProjectReviewCard key={`${item.id}-${item.attempts}-${item.status}`} item={item} onDone={() => { void load(); void refresh() }} />
          ))}
        </div>
      )}
    </>
  )
}

export default function AdminPracticePage() {
  const { refresh } = useApp()
  const [params, setParams] = useSearchParams()
  const projects = params.get('tab') === 'projects'
  const [status, setStatus] = useState('submitted')
  const [data, setData] = useState<AdminPracticeResponse | null>(null)
  const [error, setError] = useState('')

  const load = (next = status) => api.adminPractice(next).then(setData).catch((err) => setError(err.message))

  useEffect(() => {
    void load(status)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, projects])

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  return (
    <div className="page admin-practice-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Проверка работ</h1>
          <p>Решения практических заданий. Примите с оценкой 3–5 или верните на доработку с комментарием.</p>
        </div>
      </section>
      <div className="tab-row">
        {tabs.map(([key, label]) => (
          <button key={key} className={`tab-button${!projects && status === key ? ' active' : ''}`}
            onClick={() => { setParams({}); setStatus(key) }}>
            {label} · {data.counts[key]}
          </button>
        ))}
        <button className={`tab-button${projects ? ' active' : ''}`} onClick={() => setParams({ tab: 'projects' })}>
          {`Итоговые проекты · ${data.projects_pending ?? 0}`}
        </button>
      </div>
      {projects ? <ProjectsReview /> : data.items.length === 0 ? (
        <p className="panel muted">Здесь пока пусто.</p>
      ) : (
        <div className="review-queue">
          {data.items.map((item) => (
            <ReviewCard key={`${item.id}-${item.attempts}-${item.status}`} item={item} onDone={() => { void load(); void refresh() }} />
          ))}
        </div>
      )}
    </div>
  )
}
