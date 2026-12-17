import { useEffect, useState, type CSSProperties } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import Announcements from '../components/Announcements'
import DailyQuestion from '../components/DailyQuestion'
import { AchievementEmblem, RankEmblem } from '../components/Emblem'
import type { StagesResponse } from '../types'

export default function MapPage() {
  const [data, setData] = useState<StagesResponse | null>(null)
  const [error, setError] = useState('')
  const navigate = useNavigate()
  // Live values from the app context: they update after the daily question.
  const { gamification } = useApp()

  useEffect(() => {
    api.stages().then(setData).catch((err) => setError(err.message))
  }, [])

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const { progress, stages, user } = data
  const earnedBadges = gamification.badges.filter((badge) => badge.earned)

  return (
    <div className="page map-page">
      <section className="hero">
        <div className="hero-copy">
          <span className="eyebrow">Интерактивная программа</span>
          <h1>
            От первых строк кода
            <br />
            до <span>своего Django-проекта</span>
          </h1>
          <p>
            13 этапов, 200+ вопросов и практика после каждой темы. Проходите этапы
            по порядку — следующий открывается после сдачи на 80%.
          </p>
          <div className="hero-actions">
            <button
              className="primary-button"
              onClick={() => {
                const next = stages.find((stage) => stage.unlocked && !stage.passed)
                if (next) navigate(`/stage/${next.slug}`)
              }}
            >
              {progress.passed ? 'Продолжить обучение' : 'Начать обучение'}
              <span>→</span>
            </button>
            <button className="ghost-button" onClick={() => navigate('/progress')}>
              Мой прогресс
            </button>
          </div>
        </div>

        <div className="hero-panel">
          <div className="progress-ring" style={{ '--value': `${progress.percent * 3.6}deg` } as CSSProperties}>
            <div>
              <strong>{progress.percent}%</strong>
              <small>пройдено</small>
            </div>
          </div>
          <div className="hero-stats">
            <div>
              <strong>{progress.passed}/{progress.total}</strong>
              <span>этапов сдано</span>
            </div>
            <div>
              <strong>{progress.bank_total}</strong>
              <span>вопросов в банке</span>
            </div>
            <div>
              <strong>{progress.attempts}</strong>
              <span>попыток</span>
            </div>
            <div>
              <strong>{progress.average || '—'}</strong>
              <span>средний балл</span>
            </div>
          </div>
        </div>
      </section>

      <Announcements />
      <DailyQuestion />

      <section className="panel gamification-panel">
        <div className="gamification-level">
          <RankEmblem rank={gamification.rank} size={64} />
          <div>
            <span className="eyebrow">Ваш ранг</span>
            <h3>{gamification.rank.title}</h3>
            <p>
              {gamification.level_xp} / {gamification.xp_to_next} XP
              {gamification.next_rank ? ` до «${gamification.next_rank}»` : ' до следующего ранга'}
            </p>
            <span className="xp-track">
              <i style={{ width: `${gamification.level_progress}%` }} />
            </span>
          </div>
        </div>
        <div className="gamification-side">
          <div className="xp-total">
            <strong>{gamification.xp}</strong>
            <span>всего XP</span>
          </div>
          <div className="xp-total">
            <strong>{gamification.streak}</strong>
            <span>дней подряд</span>
          </div>
        </div>
        <div className="badge-list">
          {earnedBadges.map((badge) => (
            <span key={badge.code} title={`${badge.name} · ${badge.tier_name}`}>
              <AchievementEmblem code={badge.code} tier={badge.tier} size={38} />
            </span>
          ))}
          {!earnedBadges.length && (
            <p className="muted">Проходите тесты, чтобы открыть первые достижения.</p>
          )}
          <Link to="/progress" className="badge-more">
            {`Достижения: ${earnedBadges.length} из ${gamification.badges.length} →`}
          </Link>
        </div>
      </section>

      <section className="section-head">
        <div>
          <span className="eyebrow">Путь студента</span>
          <h2>Карта этапов</h2>
        </div>
        <p>
          {user.is_authenticated
            ? `Прогресс ${user.display_name} сохраняется автоматически`
            : 'Войдите, чтобы сохранить результат между устройствами'}
        </p>
      </section>

      <div className="stage-grid">
        {stages.map((stage, index) => (
          <button
            key={stage.slug}
            className={`stage-card status-${stage.status}`}
            disabled={!stage.unlocked}
            onClick={() => navigate(`/stage/${stage.slug}`)}
          >
            <div className="stage-card-top">
              <span className="stage-number">{String(stage.order).padStart(2, '0')}</span>
              <span className="stage-icon">{stage.icon}</span>
            </div>
            <h3>{stage.title}</h3>
            <p>{stage.description}</p>
            <div className="stage-meta">
              <span>{stage.questions} вопросов</span>
              <span>порог {stage.pass_percent}%</span>
            </div>
            <div className="stage-footer">
              <span className={`status-pill ${stage.status}`}>
                {stage.status === 'passed'
                  ? 'Пройден'
                  : stage.status === 'locked'
                    ? 'Заблокирован'
                    : stage.status === 'in_progress'
                      ? 'В процессе'
                      : 'Доступен'}
              </span>
              {stage.best !== null && <strong>{stage.best}%</strong>}
            </div>
            <span className="stage-line" style={{ width: `${index % 3 === 2 ? 100 : 68}%` }} />
          </button>
        ))}
      </div>
    </div>
  )
}
