import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import type { CertificateResponse } from '../types'
import { dateLocale } from '../i18n'

export default function CertificatePage() {
  const { user } = useApp()
  const [data, setData] = useState<CertificateResponse | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (user.is_authenticated) api.certificate().then(setData).catch((err) => setError(err.message))
  }, [user.is_authenticated])

  if (!user.is_authenticated) return <div className="error-state"><Link to="/login">Войдите</Link>, чтобы получить сертификат.</div>
  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  if (!data.eligible) {
    return (
      <div className="page">
        <section className="panel certificate-locked">
          <span className="eyebrow">Сертификат</span>
          <h1>Пока закрыт</h1>
          <p>{`Сертификат выдаётся после сдачи всех этапов. Сдано ${data.passed} из ${data.total}.`}</p>
          <div className="xp-track"><i style={{ width: `${((data.passed ?? 0) / (data.total || 1)) * 100}%` }} /></div>
          <Link to="/" className="primary-button">К этапам</Link>
        </section>
      </div>
    )
  }

  const date = new Date(data.completed_at!).toLocaleDateString(dateLocale(), { day: 'numeric', month: 'long', year: 'numeric' })

  return (
    <div className="page certificate-page">
      <div className="certificate-actions no-print">
        <p className="muted">Нажмите «Скачать PDF» и выберите «Сохранить как PDF» в окне печати.</p>
        <button className="primary-button" onClick={() => window.print()}>Скачать PDF</button>
      </div>
      <article className="certificate">
        <div className="certificate-border">
          <span className="certificate-brand">{'<>'} Python Academy</span>
          <h1>Сертификат</h1>
          <p className="certificate-sub">подтверждает, что</p>
          <h2>{data.name}</h2>
          <p className="certificate-text">
            {`успешно прошёл(-ла) курс программирования на Python из ${data.stages} этапов: от первых строк кода до собственного проекта.`}
          </p>
          <div className="certificate-stats">
            <div><strong>{data.average}%</strong><span>средний балл</span></div>
            <div><strong>{data.rank}</strong><span>ранг</span></div>
            <div><strong>{data.practice}</strong><span>практических работ</span></div>
          </div>
          <div className="certificate-foot">
            <div><span className="certificate-line" /><small>Преподаватель</small></div>
            <div><strong>{date}</strong><small>№ {data.number}</small></div>
          </div>
        </div>
      </article>
    </div>
  )
}
