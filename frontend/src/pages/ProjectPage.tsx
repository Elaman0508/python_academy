import { useEffect, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import RunPython from '../components/RunPython'
import type { MyProjectResponse } from '../types'

const IDEAS = [
  'Игра «Угадай число» со счётом попыток',
  'Камень, ножницы, бумага до трёх побед',
  'Викторина по любимой теме с подсчётом баллов',
  'Записная книжка или список дел с сохранением в файл',
  'Калькулятор оценок: средний балл и итоговая оценка',
  'Текстовый квест с выбором пути',
]

export default function ProjectPage() {
  const { user, refresh } = useApp()
  const [data, setData] = useState<MyProjectResponse | null>(null)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [code, setCode] = useState('')
  const [sampleInput, setSampleInput] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState(false)

  useEffect(() => {
    if (!user.is_authenticated) return
    api.myProject()
      .then((result) => {
        setData(result)
        const project = result.project
        if (project) {
          setTitle(project.title)
          setDescription(project.description)
          setCode(project.code)
          setSampleInput(project.sample_input)
        }
      })
      .catch((err) => setError(err.message))
  }, [user.is_authenticated])

  if (!user.is_authenticated) return <Navigate to="/login" replace />
  if (error && !data) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const project = data.project
  const locked = project?.status === 'accepted'

  const send = async () => {
    setBusy(true)
    setError('')
    setSent(false)
    try {
      setData(await api.sendProject({ title, description, code, sample_input: sampleInput }))
      setSent(true)
      await refresh()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page project-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Итоговый проект</h1>
          <p>Напишите свою программу — игру, бота или полезный инструмент. Учитель проверит её, а лучшие попадут в галерею.</p>
        </div>
        <Link to="/gallery" className="ghost-button">Галерея проектов →</Link>
      </section>

      <section className="panel project-rules">
        <div className="project-xp">
          {Object.entries(data.xp).reverse().map(([grade, xp]) => (
            <span key={grade} className="sub-badge accepted">{`Оценка ${grade} · +${xp} XP`}</span>
          ))}
        </div>
        <p className="muted">Идеи, если не знаете, с чего начать:</p>
        <ul className="project-ideas">
          {IDEAS.map((idea) => <li key={idea}>{idea}</li>)}
        </ul>
      </section>

      {!data.unlocked ? (
        <div className="panel muted">Итоговый проект откроется, когда вы сдадите тесты всех этапов до последнего.</div>
      ) : (
        <section className="panel">
          {project && (
            <div className="project-status">
              <span className={`sub-badge ${project.status}`}>
                {project.status === 'accepted' ? `Оценка ${project.grade} · +${project.xp} XP` : project.status_label}
              </span>
              {project.status === 'accepted' && <Link to="/gallery">Ваш проект в галерее →</Link>}
            </div>
          )}
          {project?.teacher_comment && (
            <div className={`teacher-note ${project.status}`}>
              <span className="eyebrow">Комментарий учителя</span>
              <p>{project.teacher_comment}</p>
            </div>
          )}
          <label>
            Название
            <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={100} readOnly={locked} placeholder="Например: Угадай число" />
          </label>
          <label>
            Что делает программа
            <textarea value={description} onChange={(e) => setDescription(e.target.value)} maxLength={1000} rows={3} readOnly={locked}
              placeholder="Коротко: как играть или как пользоваться, что вводить" />
          </label>
          <label>
            Код
            <textarea className="code-editor" value={code} onChange={(e) => setCode(e.target.value)} rows={16} spellCheck={false} readOnly={locked}
              placeholder={'# Ваш проект\nprint("Привет!")'} />
          </label>
          <label>
            Пример ввода для запуска (необязательно)
            <textarea value={sampleInput} onChange={(e) => setSampleInput(e.target.value)} rows={3} spellCheck={false} readOnly={locked}
              placeholder={'Каждая строка — один ответ на input()'} />
          </label>
          {code.trim() && <RunPython code={code} sampleInput={sampleInput} fixedInput />}
          {!locked && (
            <div className="hero-actions">
              <button className="primary-button" onClick={send} disabled={busy || !code.trim() || !title.trim()}>
                {busy ? 'Отправляем…' : project ? 'Отправить снова' : 'Отправить учителю'}
              </button>
            </div>
          )}
          {sent && <div className="success-note">Отправлено! Учитель проверит проект и поставит оценку.</div>}
          {error && <div className="inline-error">{error}</div>}
        </section>
      )}
    </div>
  )
}
