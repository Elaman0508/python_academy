import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useApp } from '../App'

const nav = [
  { to: '/', label: 'Карта этапов', hint: 'Главная' },
  { to: '/progress', label: 'Мой прогресс', hint: 'Статистика' },
  { to: '/leaderboard', label: 'Рейтинг', hint: 'Лучшие ученики' },
  { to: '/exam', label: 'Экзамен', hint: 'Билеты для устного экзамена' },
  { to: '/support', label: 'Поддержка', hint: 'Ошибки и идеи' },
]

export default function Layout() {
  const { user, gamification, lang, feedbackNew, logout, changeLang } = useApp()
  const navigate = useNavigate()
  const location = useLocation()

  const handleLogout = async () => {
    await logout()
    navigate('/')
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <NavLink to="/" className="brand">
          <span className="brand-mark">{'<>'}</span>
          <span>
            <strong>Python Academy</strong>
            <small>13 этапов кода</small>
          </span>
        </NavLink>

        <nav className="side-nav">
          <p className="nav-label">Обучение</p>
          {nav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
            >
              <span className="nav-dot" />
              <span>
                {item.label}
                <small>{item.hint}</small>
              </span>
            </NavLink>
          ))}

          {user.is_staff && (
            <>
              <p className="nav-label">Управление</p>
              <NavLink
                to="/admin"
                end
                className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
              >
                <span className="nav-dot violet" />
                <span>
                  Аналитика
                  <small>Студенты и отчёты</small>
                </span>
              </NavLink>
              <NavLink
                to="/admin/feedback"
                className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
              >
                <span className="nav-dot violet" />
                <span>
                  Обращения
                  <small>Сообщения учеников</small>
                </span>
                {feedbackNew > 0 && <span className="nav-count">{feedbackNew}</span>}
              </NavLink>
            </>
          )}
        </nav>

        <div className="sidebar-foot">
          <div className="lang-switch">
            <button className={lang === 'ru' ? 'active' : ''} onClick={() => changeLang('ru')}>
              RU
            </button>
            <button className={lang === 'ky' ? 'active' : ''} onClick={() => changeLang('ky')}>
              KY
            </button>
          </div>
          {user.is_authenticated ? (
            <div className="user-card">
              <div className="avatar">{user.display_name.charAt(0).toUpperCase()}</div>
              <div className="user-meta">
                <strong>{user.display_name}</strong>
                <small>@{user.username}</small>
                <NavLink to="/account" className="account-link">Сменить пароль</NavLink>
              </div>
              <button className="icon-button" title="Выйти" onClick={handleLogout}>
                ↗
              </button>
            </div>
          ) : (
            <div className="auth-links">
              <NavLink to="/login" className="login-button">
                Войти в аккаунт
              </NavLink>
              <NavLink to="/register" className="register-link">
                Регистрация
              </NavLink>
            </div>
          )}
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div>
            <span className="crumb">Python Academy</span>
            <span className="crumb-sep">/</span>
            <span className="crumb current">
              {location.pathname === '/'
                ? 'Карта этапов'
                : location.pathname.startsWith('/admin/feedback')
                  ? 'Обращения'
                  : location.pathname.startsWith('/admin')
                  ? 'Аналитика'
                  : location.pathname.startsWith('/progress')
                    ? 'Прогресс'
                    : location.pathname.startsWith('/support')
                      ? 'Поддержка'
                      : location.pathname.startsWith('/leaderboard')
                        ? 'Рейтинг'
                        : location.pathname.startsWith('/exam')
                          ? 'Экзамен'
                          : location.pathname.startsWith('/account')
                            ? 'Аккаунт'
                    : location.pathname.startsWith('/login')
                      ? 'Вход'
                      : location.pathname.startsWith('/register')
                        ? 'Регистрация'
                        : 'Обучение'}
            </span>
          </div>
          <div className="topbar-badges">
            <span className="level-badge">
              Ур. {gamification.level} · {gamification.level_name}
            </span>
            <span className="xp-badge">{gamification.xp} XP</span>
            {gamification.streak > 0 && (
              <span className="streak-badge">серия {gamification.streak} дн.</span>
            )}
            <span className="topbar-avatar">{user.display_name.charAt(0).toUpperCase()}</span>
          </div>
        </header>
        <div className="page-content">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
