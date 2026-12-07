import { useEffect, useState, type ReactNode } from 'react'
import { api } from '../api'
import type { ExamTicketsResponse } from '../types'

// Renders `code` spans from the ticket text.
function withCode(text: string): ReactNode[] {
  return text.split(/(`[^`]+`)/g).map((part, index) =>
    part.startsWith('`') && part.endsWith('`') ? <code key={index}>{part.slice(1, -1)}</code> : part,
  )
}

export default function ExamTicketsPage() {
  const [data, setData] = useState<ExamTicketsResponse | null>(null)
  const [error, setError] = useState('')
  const [drawn, setDrawn] = useState<number | null>(null)

  useEffect(() => {
    api.examTickets().then(setData).catch((err) => setError(err.message))
  }, [])

  if (error) return <div className="error-state">{error}</div>
  if (!data) return <div className="skeleton-page" />

  const draw = () => {
    const options = data.tickets.map((ticket) => ticket.number).filter((n) => n !== drawn)
    const next = options[Math.floor(Math.random() * options.length)]
    setDrawn(next)
    window.setTimeout(() => document.getElementById(`ticket-${next}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 50)
  }

  return (
    <div className="page tickets-page">
      <section className="section-head no-eyebrow admin-head">
        <div>
          <h1>{data.title}</h1>
          <p>{data.description}</p>
          <p className="muted">{data.note}</p>
        </div>
        <button className="primary-button" onClick={draw}>
          🎲 Вытянуть билет
        </button>
      </section>

      {drawn !== null && (
        <div className="inline-success ticket-drawn">
          Ваш билет — № {drawn}. Попробуйте ответить на все 5 вопросов вслух.
        </div>
      )}

      <div className="tickets-grid">
        {data.tickets.map((ticket) => (
          <article
            key={ticket.number}
            id={`ticket-${ticket.number}`}
            className={`panel ticket-card${drawn === ticket.number ? ' drawn' : ''}`}
          >
            <span className="eyebrow">Билет</span>
            <h2>№ {ticket.number}</h2>
            <ol>
              {ticket.questions.map((question) => (
                <li key={question}>{withCode(question)}</li>
              ))}
            </ol>
          </article>
        ))}
      </div>
    </div>
  )
}
