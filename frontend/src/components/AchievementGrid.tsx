import type { Badge } from '../types'
import { AchievementEmblem } from './Emblem'

const NEXT = ['Бронза', 'Серебро', 'Золото']

export default function AchievementGrid({ badges }: { badges: Badge[] }) {
  return (
    <div className="achievement-grid">
      {badges.map((badge) => {
        const percent = badge.maxed ? 100 : Math.min(100, Math.round((badge.value / badge.goal) * 100))
        return (
          <div key={badge.code} className={`achievement tier-${badge.tier}`}>
            <AchievementEmblem code={badge.code} tier={badge.tier} size={52} />
            <div className="achievement-body">
              <div className="achievement-title">
                <strong>{badge.name}</strong>
                <span>{badge.tier ? badge.tier_name : 'Не открыто'}</span>
              </div>
              <small>{badge.hint}</small>
              <div className="achievement-track"><i style={{ width: `${percent}%` }} /></div>
              <small className="achievement-next">
                {badge.maxed
                  ? `Максимум · ${badge.value}`
                  : `${badge.value} / ${badge.goal} до уровня «${NEXT[badge.tier]}»`}
              </small>
            </div>
          </div>
        )
      })}
    </div>
  )
}
