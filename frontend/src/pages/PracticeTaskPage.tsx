import { useEffect, useState, type KeyboardEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import AutoCheckReport from '../components/AutoCheck'
import SubmissionBadge from '../components/SubmissionBadge'
import { checkCode } from '../autocheck/runner'
import type { CheckResult, PracticeTaskResponse } from '../types'

export default function PracticeTaskPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const { user, refresh, lang } = useApp()
  const [data, setData] = useState<PracticeTaskResponse | null>(null)
  const [code, setCode] = useState('')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const [sent, setSent] = useState(false)
  const [checking, setChecking] = useState(false)
  const [check, setCheck] = useState<{ code: string; result: CheckResult } | null>(null)
  const [confirm, setConfirm] = useState(false)
  const [hintAsk, setHintAsk] = useState(false)
  const [hintBusy, setHintBusy] = useState(false)

  useEffect(() => {
    api.practiceTask(Number(id))
      .then((result) => {
        setData(result)
        setCode(result.task.submission?.code ?? '')
        setNote(result.task.submission?.note ?? '')
      })
      .catch((err) => setError(err.message))
  }, [id, lang])

  if (error && !data) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const { task, stage } = data
  const submission = task.submission
  const locked = submission?.status === 'accepted'

  const manual = Boolean(task.checks?.manual)
  const openHint = async () => {
    setHintBusy(true)
    try {
      const result = await api.practiceHint(task.id)
      setData({ ...data, task: { ...task, ...result.task } })
      setHintAsk(false)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setHintBusy(false)
    }
  }

  const runCheck = async () => {
    setChecking(true)
    setConfirm(false)
    const result = await checkCode(code, task.checks ?? {}, lang)
    setCheck({ code, result })
    setChecking(false)
    return result
  }

  // Before sending, run the examples; on failure the student can still send.
  const trySend = async () => {
    if (manual) return send()
    const result = check?.code === code ? check.result : await runCheck()
    if (result.passed) return send()
    setConfirm(true)
  }

  const send = async () => {
    setSending(true)
    setConfirm(false)
    setError('')
    setSent(false)
    try {
      const result = await api.submitPractice(task.id, code, note)
      setData(result)
      setSent(true)
      await refresh()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setSending(false)
    }
  }

  // Tab inserts spaces instead of leaving the editor.
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== 'Tab') return
    event.preventDefault()
    const area = event.currentTarget
    const { selectionStart, selectionEnd } = area
    const next = `${code.slice(0, selectionStart)}    ${code.slice(selectionEnd)}`
    setCode(next)
    requestAnimationFrame(() => {
      area.selectionStart = area.selectionEnd = selectionStart + 4
    })
  }

  return (
    <div className="page practice-task-page">
      <button className="back-link" onClick={() => navigate('/practice')}>← Все задания</button>

      <section className="panel task-hero">
        <span className="eyebrow">
          Этап {String(stage.order).padStart(2, '0')} · {stage.title} · {task.is_project ? 'Мини-проект' : `Задание ${task.order}`}
        </span>
        <h1>{task.title}</h1>
        <p className="task-text">{task.description}</p>
        <SubmissionBadge submission={submission} />
        {user.is_staff && task.hint && <p className="hint"><strong>Подсказка (видит только учитель):</strong> {task.hint}</p>}
        {!user.is_staff && task.hint && (
          <div className="hint-box">
            <strong>💡 Подсказка</strong>
            <p>{task.hint}</p>
            {task.hint_used && !locked && <small className="muted">Подсказка открыта: оценка за это задание — не выше 4.</small>}
          </div>
        )}
        {!user.is_staff && user.is_authenticated && data.unlocked && task.has_hint && !task.hint && (
          hintAsk ? (
            <div className="hint-box ask">
              <span>{locked ? 'Задание уже принято, подсказка ни на что не повлияет.' : 'Если открыть подсказку, максимальная оценка за задание станет 4 вместо 5. Открыть?'}</span>
              <div className="hero-actions">
                <button className="ghost-button small" onClick={openHint} disabled={hintBusy}>{hintBusy ? 'Открываем…' : 'Да, показать'}</button>
                <button className="ghost-button small" onClick={() => setHintAsk(false)}>Нет, попробую сам</button>
              </div>
            </div>
          ) : (
            <button className="hint-button" onClick={() => setHintAsk(true)}>💡 Застрял? Показать подсказку</button>
          )
        )}
        {task.answer && <pre className="question-code">{task.answer}</pre>}
      </section>

      {submission?.teacher_comment && (
        <section className={`panel teacher-note ${submission.status}`}>
          <span className="eyebrow">Комментарий учителя</span>
          <p>{submission.teacher_comment}</p>
        </section>
      )}

      {!user.is_authenticated ? (
        <div className="panel"><Link to="/login">Войдите</Link>, чтобы отправить решение.</div>
      ) : !data.unlocked ? (
        <div className="panel muted">Это задание откроется после сдачи теста предыдущего этапа.</div>
      ) : (
        <section className="panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">Ваше решение</span>
              <h2>{locked ? 'Решение принято' : 'Вставьте код'}</h2>
            </div>
            {submission && <span className="muted small">Отправок: {submission.attempts}</span>}
          </div>
          <textarea
            className="code-editor"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            onKeyDown={onKeyDown}
            placeholder={'# Напишите код здесь\nprint("Привет")'}
            spellCheck={false}
            readOnly={locked}
            rows={14}
          />
          {!locked && (
            <>
              <input
                className="note-input"
                value={note}
                onChange={(event) => setNote(event.target.value)}
                placeholder="Комментарий для учителя (необязательно)"
                maxLength={500}
              />
              <div className="hero-actions">
                {!manual && (
                  <button className="ghost-button" onClick={runCheck} disabled={checking || sending || !code.trim()}>
                    {checking ? 'Проверяем…' : 'Проверить код'}
                  </button>
                )}
                <button className="primary-button" onClick={trySend} disabled={sending || checking || !code.trim()}>
                  {sending ? 'Отправляем…' : submission ? 'Отправить снова' : 'Отправить на проверку'}
                </button>
              </div>
              {checking && !check && <p className="muted small">Первый запуск загружает Python в браузер, это займёт до 10 секунд.</p>}
              {manual && <p className="muted small">Это задание проверяет только учитель: автопроверки нет.</p>}
            </>
          )}
          {check && !locked && (
            <>
              {check.code !== code && <p className="muted small">Код изменился после проверки. Нажмите «Проверить код» ещё раз.</p>}
              <AutoCheckReport result={check.result} />
            </>
          )}
          {confirm && (
            <div className="autocheck-confirm">
              <span>Автопроверка нашла ошибки. Исправьте код или всё равно отправьте учителю.</span>
              <button className="ghost-button small" onClick={send} disabled={sending}>Всё равно отправить</button>
            </div>
          )}
          {sent && <div className="success-note">Отправлено! Учитель проверит и поставит оценку.</div>}
          {error && <div className="inline-error">{error}</div>}
        </section>
      )}
    </div>
  )
}
