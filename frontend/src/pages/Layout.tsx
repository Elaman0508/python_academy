import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useApp } from '../App'
import Avatar from '../components/Avatar'
import { RankEmblem } from '../components/Emblem'

const crumbs: [string, string][] = [
  ['/admin/feedback', 'Обращения'],
  ['/admin/practice', 'Проверка работ'],
  ['/practice', 'Практика'],
  ['/videos', 'Видеоуроки'],
  ['/project', 'Итоговый проект'],
  ['/gallery', 'Галерея проектов'],
  ['/certificate', 'Сертификат'],
  ['/admin', 'Аналитика'],
  ['/progress', 'Прогресс'],
  ['/support', 'Поддержка'],
  ['/leaderboard', 'Рейтинг'],
  ['/duels', 'Дуэли'],
  ['/students', 'Профиль ученика'],
  ['/exam', 'Экзамен'],
  ['/account', 'Профиль'],
  ['/login', 'Вход'],
  ['/register', 'Регистрация'],
]

function crumbFor(pathname: string) {
  if (pathname === '/') return 'Карта этапов'
  return crumbs.find(([prefix]) => pathname.startsWith(prefix))?.[1] ?? 'Обучение'
}

const nav = [
  { to: '/', label: 'Карта этапов', hint: 'Главная' },
  { to: '/videos', label: 'Видеоуроки', hint: 'Смотреть уроки' },
  { to: '/progress', label: 'Мой прогресс', hint: 'Статистика' },
  { to: '/practice', label: 'Практика', hint: 'Задания с проверкой' },
  { to: '/gallery', label: 'Галерея проектов', hint: 'Итоговые работы' },
  { to: '/leaderboard', label: 'Рейтинг', hint: 'Лучшие ученики' },
  { to: '/duels', label: 'Дуэли', hint: 'Сразись с одноклассником' },
  { to: '/exam', label: 'Экзамен', hint: 'Билеты для устного экзамена' },
  { to: '/support', label: 'Поддержка', hint: 'Ошибки и идеи' },
]

export default function Layout() {
  const { user, gamification, lang, feedbackNew, duelsMyTurn, practiceCounts, logout, changeLang } = useApp()
  const navigate = useNavigate()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)

  // Close the phone menu after moving to another page.
  useEffect(() => setMenuOpen(false), [location.pathname])

  const handleLogout = async () => {
    await logout()
    navigate('/')
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar${menuOpen ? ' menu-open' : ''}`}>
        <div className="sidebar-top">
        <NavLink to="/" className="brand">
          <span className="brand-mark">{'<>'}</span>
          <span>
            <strong>Python Academy</strong>
            <small>13 этапов кода</small>
          </span>
        </NavLink>
        <button
          className="menu-toggle"
          aria-label={menuOpen ? 'Закрыть меню' : 'Открыть меню'}
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? '✕' : '☰'}
          {!menuOpen && ((user.is_staff && (feedbackNew > 0 || practiceCounts.pending > 0)) || duelsMyTurn > 0 || practiceCounts.returned > 0) && <span className="menu-dot" />}
        </button>
        </div>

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
              {item.to === '/duels' && duelsMyTurn > 0 && <span className="nav-count">{duelsMyTurn}</span>}
              {item.to === '/practice' && practiceCounts.returned > 0 && <span className="nav-count">{practiceCounts.returned}</span>}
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
                to="/admin/practice"
                className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
              >
                <span className="nav-dot violet" />
                <span>
                  Проверка работ
                  <small>Практика учеников</small>
                </span>
                {practiceCounts.pending > 0 && <span className="nav-count">{practiceCounts.pending}</span>}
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
              <Avatar name={user.display_name} url={user.avatar_url} />
              <div className="user-meta">
                <strong>{user.display_name}</strong>
                <small>@{user.username}</small>
                <NavLink to="/account" className="account-link">Мой профиль</NavLink>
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
              {crumbFor(location.pathname)}
            </span>
          </div>
          <div className="topbar-badges">
            <span className="level-badge rank-badge">
              <RankEmblem rank={gamification.rank} size={20} />
              {gamification.rank.title}
            </span>
            <span className="xp-badge">{gamification.xp} XP</span>
            {gamification.streak > 0 && (
              <span className="streak-badge" title="Дней подряд">🔥 {gamification.streak}</span>
            )}
            {user.is_authenticated ? (
              <Link to="/account" title="Мой профиль">
                <Avatar name={user.display_name} url={user.avatar_url} className="topbar-avatar" />
              </Link>
            ) : (
              <Avatar name={user.display_name} className="topbar-avatar" />
            )}
          </div>
        </header>
        <div className="page-content">
          {/* A language switch reloads the page's data; a running test or duel keeps its state. */}
          <Outlet key={/\/test$|^\/duels\/\d/.test(location.pathname) ? 'keep' : lang} />
        </div>
      </main>
    </div>
  )
}
