import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import Avatar from '../components/Avatar'
import type { Duel, DuelsResponse } from '../types'
import { t } from '../i18n'

const outcomeLabel = { win: 'Победа', loss: 'Поражение', draw: 'Ничья' }

function score(side: Duel['me']) {
  return side.correct === null ? '—' : String(side.correct)
}

function DuelRow({ duel, onDecline }: { duel: Duel; onDecline: (duel: Duel) => void }) {
  const navigate = useNavigate()
  let state: string
  if (duel.status === 'pending') {
    if (duel.can_play) state = duel.role === 'opponent' ? 'Вас вызвали!' : 'Сыграйте свою часть'
    else state = 'Ждём соперника'
  } else if (duel.outcome) {
    state = outcomeLabel[duel.outcome]
  } else {
    state = duel.status_label
  }
  return (
    <div className={`duel-row ${duel.outcome ?? duel.status}${duel.can_play ? ' my-turn' : ''}`}>
      <Avatar name={duel.rival.display_name} url={duel.rival.avatar_url} size="small" />
      <div className="duel-who">
        <strong>{duel.role === 'challenger' ? 'Вы → ' : ''}{duel.rival.display_name}{duel.role === 'opponent' ? ' → вы' : ''}</strong>
        <small>{duel.stage} · {duel.total} вопросов</small>
      </div>
      <div className="duel-score">
        <strong>{score(duel.me)} : {score(duel.them)}</strong>
        <small>{state}</small>
      </div>
      <div className="duel-actions">
        {duel.can_play && (
          <button className="primary-button small" onClick={() => navigate(`/duels/${duel.id}`)}>
            {duel.me.started ? 'Продолжить' : 'Играть'}
          </button>
        )}
        {duel.can_decline && (
          <button className="ghost-button small" onClick={() => onDecline(duel)}>Отклонить</button>
        )}
        {!duel.can_play && duel.me.finished && (
          <button className="ghost-button small" onClick={() => navigate(`/duels/${duel.id}`)}>Разбор</button>
        )}
        {duel.outcome && <span className="xp-badge">+{duel.xp} XP</span>}
      </div>
    </div>
  )
}

export default function DuelsPage() {
  const { user, refresh } = useApp()
  const [data, setData] = useState<DuelsResponse | null>(null)
  const [error, setError] = useState('')

  const load = () => api.duels().then(setData).catch((err) => setError(err.message))

  useEffect(() => {
    if (user.is_authenticated) void load()
  }, [user.is_authenticated])

  if (!user.is_authenticated) {
    return (
      <div className="page">
        <section className="section-head no-eyebrow">
          <div>
            <h1>Дуэли</h1>
            <p><Link to="/login">Войдите</Link>, чтобы вызывать одноклассников на дуэль.</p>
          </div>
        </section>
      </div>
    )
  }
  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const decline = async (duel: Duel) => {
    if (!window.confirm(t(`Отклонить дуэль с ${duel.rival.display_name}?`))) return
    try {
      await api.declineDuel(duel.id)
      await Promise.all([load(), refresh()])
    } catch (err) {
      setError((err as Error).message)
    }
  }

  const myTurn = data.active.filter((duel) => duel.can_play)
  const waiting = data.active.filter((duel) => !duel.can_play)

  return (
    <div className="page duels-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Дуэли ⚔️</h1>
          <p>
            Вызовите одноклассника в <Link to="/leaderboard">рейтинге</Link>. Оба отвечают на одни и те же
            10 вопросов: побеждает тот, у кого больше правильных, при равенстве — кто быстрее.
          </p>
        </div>
      </section>

      <div className="kpi-grid compact duel-kpis">
        <div className="kpi-card accent-violet"><span>Победы</span><strong>{data.wins}</strong><small>всего</small></div>
        <div className="kpi-card accent-teal"><span>За победу</span><strong>+{data.xp.played + data.xp.win}</strong><small>XP</small></div>
        <div className="kpi-card accent-amber"><span>За ничью</span><strong>+{data.xp.played + data.xp.draw}</strong><small>XP</small></div>
        <div className="kpi-card accent-slate"><span>За участие</span><strong>+{data.xp.played}</strong><small>XP</small></div>
      </div>

      {myTurn.length > 0 && (
        <section className="panel">
          <div className="panel-head"><h2>Ваш ход</h2></div>
          <div className="duel-list">
            {myTurn.map((duel) => <DuelRow key={duel.id} duel={duel} onDecline={decline} />)}
          </div>
        </section>
      )}

      {waiting.length > 0 && (
        <section className="panel">
          <div className="panel-head"><h2>Ждём соперника</h2></div>
          <div className="duel-list">
            {waiting.map((duel) => <DuelRow key={duel.id} duel={duel} onDecline={decline} />)}
          </div>
        </section>
      )}

      <section className="panel">
        <div className="panel-head"><h2>История</h2></div>
        {data.history.length ? (
          <div className="duel-list">
            {data.history.map((duel) => <DuelRow key={duel.id} duel={duel} onDecline={decline} />)}
          </div>
        ) : (
          <p className="muted">
            Дуэлей пока не было. Откройте <Link to="/leaderboard">рейтинг</Link> и нажмите «Вызвать».
          </p>
        )}
        <p className="muted small">Дуэль, которую не сыграли за 3 дня, сгорает без XP.</p>
      </section>
    </div>
  )
}
