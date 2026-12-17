import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import AchievementGrid from '../components/AchievementGrid'
import Avatar from '../components/Avatar'
import { RankEmblem } from '../components/Emblem'
import type { StudentProfileResponse } from '../types'
import { dateLocale, t } from '../i18n'

const outcomeLabel = { win: 'Победа', loss: 'Поражение', draw: 'Ничья' }

export default function StudentProfilePage() {
  const { id = '' } = useParams()
  const { user } = useApp()
  const navigate = useNavigate()
  const [data, setData] = useState<StudentProfileResponse | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setData(null)
    api.studentProfile(Number(id)).then(setData).catch((err) => setError(err.message))
  }, [id])

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const { student, gamification, stages, duels } = data
  const passed = stages.filter((stage) => stage.passed).length
  const earned = gamification.badges.filter((badge) => badge.earned).length

  const challenge = async () => {
    if (!window.confirm(t(`Вызвать ${student.display_name} на дуэль?`))) return
    try {
      const { duel } = await api.createDuel(student.id)
      navigate(`/duels/${duel.id}`)
    } catch (err) {
      window.alert((err as Error).message)
    }
  }

  return (
    <div className="page student-profile-page">
      <button className="back-link" onClick={() => navigate(-1)}>← Назад</button>

      <section className={`panel profile-hero rank-${gamification.rank.code}`}>
        <Avatar name={student.display_name} url={student.avatar_url} size="xl" />
        <div className="profile-hero-main">
          <span className="eyebrow">{student.is_me ? 'Ваш публичный профиль' : 'Профиль ученика'}</span>
          <h1>{student.display_name}</h1>
          <p className="muted">
            @{student.username} · на сайте с {new Date(student.joined).toLocaleDateString(dateLocale())}
          </p>
          {student.bio && <p className="profile-bio">{student.bio}</p>}
          <div className="hero-actions">
            {data.can_challenge && (
              <button className="primary-button" onClick={challenge}>Вызвать на дуэль <span>⚔</span></button>
            )}
            {student.is_me && <Link to="/account" className="ghost-button">Редактировать профиль</Link>}
            {user.is_staff && !student.is_staff && (
              <Link to={`/admin/student/${student.id}`} className="ghost-button">Аналитика ученика</Link>
            )}
          </div>
        </div>
        <div className="profile-rank">
          <RankEmblem rank={gamification.rank} size={96} />
          <strong>{gamification.rank.title}</strong>
          <small>{gamification.xp} XP</small>
        </div>
      </section>

      <div className="kpi-grid compact">
        <div className="kpi-card accent-violet"><span>Этапов сдано</span><strong>{passed}/{stages.length}</strong><small>программа курса</small></div>
        <div className="kpi-card accent-teal"><span>Достижения</span><strong>{earned}/{gamification.badges.length}</strong><small>открыто</small></div>
        <div className="kpi-card accent-amber"><span>Серия</span><strong>{gamification.streak}</strong><small>дней подряд</small></div>
        <div className="kpi-card accent-rose"><span>Дуэли</span><strong>{duels.wins}–{duels.losses}</strong><small>побед – поражений{duels.draws ? `, ничьих ${duels.draws}` : ''}</small></div>
      </div>

      <section className="panel">
        <div className="panel-head"><div><span className="eyebrow">Коллекция</span><h2>Достижения</h2></div></div>
        <AchievementGrid badges={gamification.badges} />
      </section>

      <div className="analytics-grid profile-columns">
        <section className="panel">
          <div className="panel-head"><div><span className="eyebrow">Программа</span><h2>Этапы</h2></div></div>
          <div className="profile-stages">
            {stages.map((stage) => (
              <div key={stage.order} className={`profile-stage${stage.passed ? ' done' : ''}`}>
                <span className="stage-order">{String(stage.order).padStart(2, '0')}</span>
                <span className="stage-name">{stage.title}</span>
                <strong>{stage.best !== null && stage.best !== undefined ? `${stage.best}%` : '—'}</strong>
              </div>
            ))}
          </div>
        </section>

        <section className="panel">
          <div className="panel-head"><div><span className="eyebrow">Арена</span><h2>Последние дуэли</h2></div></div>
          {duels.recent.length ? (
            <div className="duel-list">
              {duels.recent.map((duel, index) => (
                <div key={index} className={`duel-row ${duel.outcome}`}>
                  <Avatar name={duel.rival.display_name} url={duel.rival.avatar_url} size="small" />
                  <div className="duel-who">
                    <strong>против {duel.rival.display_name}</strong>
                    <small>{new Date(duel.date).toLocaleDateString(dateLocale())}</small>
                  </div>
                  <div className="duel-score">
                    <strong>{duel.score}</strong>
                    <small>{outcomeLabel[duel.outcome]}</small>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="muted">Дуэлей пока не было.</p>
          )}
        </section>
      </div>
    </div>
  )
}
