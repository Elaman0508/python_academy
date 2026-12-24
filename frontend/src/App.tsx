import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { api } from './api'
import type { Bootstrap, Gamification, Lang, User } from './types'
import AccountPage from './pages/AccountPage'
import AdminFeedbackPage from './pages/AdminFeedbackPage'
import DuelPage from './pages/DuelPage'
import DuelsPage from './pages/DuelsPage'
import AdminPracticePage from './pages/AdminPracticePage'
import CertificatePage from './pages/CertificatePage'
import VideosPage from './pages/VideosPage'
import GalleryPage from './pages/GalleryPage'
import ProjectPage from './pages/ProjectPage'
import PracticePage from './pages/PracticePage'
import PracticeTaskPage from './pages/PracticeTaskPage'
import StudentProfilePage from './pages/StudentProfilePage'
import ExamTicketsPage from './pages/ExamTicketsPage'
import LeaderboardPage from './pages/LeaderboardPage'
import AdminPage from './pages/AdminPage'
import AdminStudentPage from './pages/AdminStudentPage'
import Layout from './pages/Layout'
import LessonPage from './pages/LessonPage'
import LoginPage from './pages/LoginPage'
import MapPage from './pages/MapPage'
import NotFound from './pages/NotFound'
import ProgressPage from './pages/ProgressPage'
import RegisterPage from './pages/RegisterPage'
import SupportPage from './pages/SupportPage'
import ResultPage from './pages/ResultPage'
import TestPage from './pages/TestPage'
import { setInterfaceLang } from './i18n'

interface AppContextValue {
  user: User
  gamification: Gamification
  lang: Lang
  feedbackNew: number
  duelsMyTurn: number
  practiceCounts: { pending: number; returned: number }
  telegramBot: string
  loading: boolean
  refresh: () => Promise<void>
  login: (username: string, password: string) => Promise<User>
  register: (body: { username: string; password: string; first_name: string; last_name: string }) => Promise<User>
  telegramLogin: (data: Record<string, unknown>) => Promise<{ user: User; created: boolean }>
  logout: () => Promise<void>
  changeLang: (lang: Lang) => Promise<void>
}

const AppContext = createContext<AppContextValue | null>(null)

const emptyUser: User = {
  id: null,
  username: '',
  display_name: 'Гость',
  first_name: '',
  last_name: '',
  bio: '',
  avatar_url: null,
  email: '',
  is_staff: false,
  is_authenticated: false,
}

const emptyGamification: Gamification = {
  xp: 0,
  level: 1,
  level_name: 'Новичок',
  level_xp: 0,
  xp_to_next: 500,
  level_progress: 0,
  streak: 0,
  rank: { code: 'bronze', name: 'Бронза', division: 'III', title: 'Бронза III' },
  badges: [],
}

export function useApp() {
  const value = useContext(AppContext)
  if (!value) throw new Error('useApp must be used inside App')
  return value
}

export default function App() {
  const [boot, setBoot] = useState<Bootstrap | null>(null)
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    try {
      setBoot(await api.bootstrap())
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const login = useCallback(async (username: string, password: string) => {
    const result = await api.login(username, password)
    setBoot(await api.bootstrap())
    setLoading(false)
    return result.user
  }, [])

  const register = useCallback(async (body: { username: string; password: string; first_name: string; last_name: string }) => {
    const result = await api.register(body)
    setBoot(await api.bootstrap())
    return result.user
  }, [])

  const telegramLogin = useCallback(async (data: Record<string, unknown>) => {
    const result = await api.telegramAuth(data)
    setBoot(await api.bootstrap())
    return result
  }, [])

  const logout = useCallback(async () => {
    await api.logout()
    await refresh()
  }, [refresh])

  const changeLang = useCallback(async (lang: Lang) => {
    const result = await api.setLang(lang)
    setBoot((current) => (current ? { ...current, lang: result.lang } : current))
  }, [])

  const currentLang = boot?.lang ?? 'ru'
  useEffect(() => {
    setInterfaceLang(currentLang)
  }, [currentLang])

  const value = useMemo<AppContextValue>(() => ({
    user: boot?.user ?? emptyUser,
    gamification: boot?.gamification ?? emptyGamification,
    lang: boot?.lang ?? 'ru',
    feedbackNew: boot?.feedback_new ?? 0,
    duelsMyTurn: boot?.duels_my_turn ?? 0,
    practiceCounts: boot?.practice ?? { pending: 0, returned: 0 },
    telegramBot: boot?.telegram_bot ?? '',
    loading,
    refresh,
    login,
    register,
    telegramLogin,
    logout,
    changeLang,
  }), [boot, loading, refresh, login, register, telegramLogin, logout, changeLang])

  if (loading) {
    return (
      <div className="boot-screen">
        <div className="boot-orb" />
        <p>Загружаем академию…</p>
      </div>
    )
  }

  return (
    <AppContext.Provider value={value}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<MapPage />} />
          <Route path="login" element={<LoginPage />} />
          <Route path="register" element={<RegisterPage />} />
          <Route path="stage/:slug" element={<LessonPage />} />
          <Route path="stage/:slug/test" element={<TestPage />} />
          <Route path="stage/:slug/result" element={<ResultPage />} />
          <Route path="progress" element={<ProgressPage />} />
          <Route path="support" element={<SupportPage />} />
          <Route path="leaderboard" element={<LeaderboardPage />} />
          <Route path="students/:id" element={<StudentProfilePage />} />
          <Route path="videos" element={<VideosPage />} />
          <Route path="practice" element={<PracticePage />} />
          <Route path="practice/:id" element={<PracticeTaskPage />} />
          <Route path="certificate" element={<CertificatePage />} />
          <Route path="project" element={<ProjectPage />} />
          <Route path="gallery" element={<GalleryPage />} />
          <Route
            path="admin/practice"
            element={value.user.is_staff ? <AdminPracticePage /> : <Navigate to="/login" replace />}
          />
          <Route path="duels" element={<DuelsPage />} />
          <Route path="duels/:id" element={<DuelPage />} />
          <Route path="exam" element={<ExamTicketsPage />} />
          <Route path="account" element={<AccountPage />} />
          <Route
            path="admin"
            element={value.user.is_staff ? <AdminPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="admin/feedback"
            element={value.user.is_staff ? <AdminFeedbackPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="admin/student/:id"
            element={value.user.is_staff ? <AdminStudentPage /> : <Navigate to="/login" replace />}
          />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </AppContext.Provider>
  )
}
