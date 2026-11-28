import { useNavigate } from 'react-router-dom'

export default function NotFound() {
  const navigate = useNavigate()
  return (
    <div className="empty-state">
      <h1>Страница не найдена</h1>
      <p>Похоже, этого маршрута нет в академии.</p>
      <button className="primary-button" onClick={() => navigate('/')}>
        На главную
      </button>
    </div>
  )
}
