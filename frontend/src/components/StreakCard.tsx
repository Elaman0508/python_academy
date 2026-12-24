import type { Gamification } from '../types'
import { dateLocale } from '../i18n'

// "🔥 N days in a row" with the last seven days, so a student sees what keeps it going.
export default function StreakCard({ gamification, own = true }: { gamification: Gamification; own?: boolean }) {
  const { streak, best_streak: best = streak, active_today: today = false, week = [] } = gamification
  const status = !own
    ? null
    : streak === 0
      ? 'Пройдите тест, вопрос дня или отправьте задание — и огонёк загорится.'
      : today
        ? 'Сегодня вы уже занимались. Приходите завтра, чтобы серия выросла!'
        : 'Сегодня вы ещё не занимались — сделайте что-нибудь, иначе серия сгорит.'
  return (
    <section className={`panel streak-card${streak > 0 ? ' lit' : ''}${own && streak > 0 && !today ? ' warn' : ''}`}>
      <div className="streak-flame" aria-hidden="true">{streak > 0 ? '🔥' : '🪵'}</div>
      <div className="streak-main">
        <span className="eyebrow">Серия дней</span>
        <strong>{`Занимаюсь ${streak} дн. подряд`}</strong>
        <small className="muted">{`Лучшая серия: ${best} дн.`}</small>
        {status && <p className="streak-status">{status}</p>}
      </div>
      {week.length > 0 && (
        <ol className="streak-week">
          {week.map((day) => (
            <li key={day.date} className={day.active ? 'on' : ''} title={day.date}>
              <i>{day.active ? '🔥' : ''}</i>
              <small>{new Date(`${day.date}T12:00:00`).toLocaleDateString(dateLocale(), { weekday: 'short' })}</small>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
