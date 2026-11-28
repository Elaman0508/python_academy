import type { WeakTopic } from '../types'

interface Props {
  topics: WeakTopic[]
  title?: string
  hint?: string
  onRetry?: (topic: WeakTopic) => void
}

export default function WeakTopicsPanel({ topics, title = 'Слабые темы', hint, onRetry }: Props) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <span className="eyebrow">Аналитика ответов</span>
          <h2>{title}</h2>
        </div>
        {hint && <span className="muted">{hint}</span>}
      </div>
      <div className="weak-topics">
        {topics.map((topic) => (
          <div key={`${topic.stage_slug}-${topic.topic}`} className="weak-topic">
            <div className="weak-topic-main">
              <strong>{topic.topic}</strong>
              <span className="muted">{topic.stage}</span>
            </div>
            <div className="weak-topic-meter">
              <span className="weak-topic-track">
                <i style={{ width: `${topic.correct_rate}%` }} />
              </span>
              <span className="weak-topic-rate">{topic.correct_rate}%</span>
            </div>
            <span className="muted weak-topic-count">{topic.attempts} ответов</span>
            {onRetry && (
              <button className="ghost-button small" onClick={() => onRetry(topic)}>
                Повторить
              </button>
            )}
          </div>
        ))}
        {!topics.length && <p className="muted center">Пока нет данных по ответам</p>}
      </div>
    </section>
  )
}
