import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import Avatar from '../components/Avatar'
import type { LeaderboardResponse, LeaderRow } from '../types'

const medals = ['🥇', '🥈', '🥉']

function Row({ row, staff, onChallenge }: {
  row: LeaderRow
  staff: boolean
  onChallenge: ((row: LeaderRow) => void) | null
}) {
  const name = (
    <span>
      <strong>{row.display_name}</strong>
      <small>@{row.username}</small>
    </span>
  )
  return (
    <tr className={row.is_me ? 'is-me' : ''}>
      <td className="rank-cell">{medals[row.rank - 1] ?? row.rank}</td>
      <td>
        <div className="student-cell">
          <Avatar name={row.display_name} url={row.avatar_url} size="small" />
          {staff && row.user_id ? <Link to={`/admin/student/${row.user_id}`}>{name}</Link> : name}
          {row.is_me && <span className="me-tag">это вы</span>}
        </div>
        {row.badges.length > 0 && (
          <div className="row-badges" title={row.badges.map((badge) => badge.name).join(', ')}>
            {row.badges.slice(-6).map((badge) => <span key={badge.name}>{badge.icon}</span>)}
            {row.badges.length > 6 && <small>+{row.badges.length - 6}</small>}
          </div>
        )}
      </td>
      <td><strong>{row.xp}</strong> XP</td>
      <td>Ур. {row.level} · {row.level_name}</td>
      <td>{row.passed}/13</td>
      <td>{row.streak > 0 ? `🔥 ${row.streak}` : '—'}</td>
      {onChallenge && (
        <td>
          {!row.is_me && (
            <button className="ghost-button small" onClick={() => onChallenge(row)}>⚔️ Вызвать</button>
          )}
        </td>
      )}
    </tr>
  )
}

export default function LeaderboardPage() {
  const { user } = useApp()
  const [period, setPeriod] = useState<'all' | 'week'>('all')
  const [data, setData] = useState<LeaderboardResponse | null>(null)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const challenge = user.is_authenticated
    ? async (row: LeaderRow) => {
        if (!window.confirm(`Вызвать ${row.display_name} на дуэль? 10 вопросов, кто больше ответит верно.`)) return
        try {
          const { duel } = await api.createDuel(row.challenge_id)
          navigate(`/duels/${duel.id}`)
        } catch (err) {
          window.alert((err as Error).message)
        }
      }
    : null

  useEffect(() => {
    api.leaderboard(period).then(setData).catch((err) => setError(err.message))
  }, [period])

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const meOutside = data.me && !data.rows.some((row) => row.is_me)

  return (
    <div className="page leaderboard-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Рейтинг учеников</h1>
          <p>XP начисляются за тесты, вопрос дня и дуэли. Тренировки по ошибкам не учитываются. Нажмите «Вызвать», чтобы сразиться с одноклассником.</p>
        </div>
      </section>

      <div className="tab-row">
        <button className={`tab-button${period === 'all' ? ' active' : ''}`} onClick={() => setPeriod('all')}>
          За всё время
        </button>
        <button className={`tab-button${period === 'week' ? ' active' : ''}`} onClick={() => setPeriod('week')}>
          За 7 дней
        </button>
      </div>

      <section className="panel">
        {data.rows.length === 0 ? (
          <p className="muted">
            {period === 'week' ? 'За эту неделю пока никто не набрал XP.' : 'Пока никто не прошёл ни одного теста.'}{' '}
            Будьте первым!
          </p>
        ) : (
          <div className="table-wrap">
            <table className="data-table leaderboard-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Ученик</th>
                  <th>{period === 'week' ? 'XP за неделю' : 'XP'}</th>
                  <th>Уровень</th>
                  <th>Этапов</th>
                  <th>Серия</th>
                  {challenge && <th>Дуэль</th>}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => <Row key={row.rank} row={row} staff={user.is_staff} onChallenge={challenge} />)}
                {meOutside && data.me && (
                  <>
                    <tr className="gap-row"><td colSpan={challenge ? 7 : 6}>…</td></tr>
                    <Row row={data.me} staff={user.is_staff} onChallenge={challenge} />
                  </>
                )}
              </tbody>
            </table>
          </div>
        )}
        {!user.is_authenticated && (
          <p className="muted support-note">
            <Link to="/register">Зарегистрируйтесь</Link>, чтобы попасть в рейтинг.
          </p>
        )}
      </section>
    </div>
  )
}
