import type {
  AdminAnalytics,
  AdminFeedbackResponse,
  ExamTicketsResponse,
  LeaderboardResponse,
  FeedbackItem,
  FeedbackListResponse,
  AdminStudentResponse,
  Attempt,
  AdminPracticeResponse,
  AdminProjectsResponse,
  FinalProject,
  MyProjectResponse,
  PracticeTask,
  Announcement,
  Bootstrap,
  CertificateResponse,
  PracticeOverview,
  PracticeTaskResponse,
  Submission,
  VideoLesson,
  DailyResponse,
  Duel,
  DuelsResponse,
  Gamification,
  Question,
  StudentProfileResponse,
  Lang,
  ProgressResponse,
  StageDetail,
  StagesResponse,
  SubmitResponse,
  User,
} from './types'

function getCookie(name: string): string {
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`))
  return match ? decodeURIComponent(match[2]) : ''
}

async function request<T>(url: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(url, {
    credentials: 'same-origin',
    ...options,
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': getCookie('csrftoken'),
      ...(options.headers || {}),
    },
  })
  if (!response.ok) {
    let message = `Ошибка ${response.status}`
    try {
      const data = await response.json()
      message = data.error || data.detail || message
    } catch {
      // ignore
    }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

const post = <T>(url: string, body?: unknown) =>
  request<T>(url, { method: 'POST', body: JSON.stringify(body ?? {}) })

export const api = {
  bootstrap: () => request<Bootstrap>('/api/bootstrap/'),
  login: (username: string, password: string) =>
    post<{ user: User }>('/api/auth/login/', { username, password }),
  register: (body: { username: string; password: string; first_name: string; last_name: string }) =>
    post<{ user: User }>('/api/auth/register/', body),
  updateProfile: (body: { first_name: string; last_name: string; bio: string }) =>
    post<{ user: User }>('/api/profile/', body),
  uploadAvatar: (image: string) => post<{ user: User }>('/api/profile/avatar/', { image }),
  deleteAvatar: () => request<{ user: User }>('/api/profile/avatar/', { method: 'DELETE' }),
  logout: () => post<{ ok: boolean }>('/api/auth/logout/'),
  setLang: (lang: Lang) => post<{ lang: Lang }>('/api/lang/', { lang }),
  stages: () => request<StagesResponse>('/api/stages/'),
  stage: (slug: string) => request<StageDetail>(`/api/stages/${slug}/`),
  start: (slug: string) => post<Attempt>(`/api/stages/${slug}/start/`),
  retry: (slug: string, topic: string) =>
    post<Attempt>(`/api/stages/${slug}/retry/`, { topic }),
  attempt: (slug: string) =>
    request<{ attempt: Attempt | null; result?: unknown }>(`/api/stages/${slug}/attempt/`),
  submit: (slug: string, answers: Record<string, string[]>) =>
    post<SubmitResponse>(`/api/stages/${slug}/submit/`, { answers }),
  progress: () => request<ProgressResponse>('/api/progress/'),
  adminAnalytics: (params: { q?: string; status?: string } = {}) => {
    const query = new URLSearchParams()
    if (params.q) query.set('q', params.q)
    if (params.status) query.set('status', params.status)
    const suffix = query.toString()
    return request<AdminAnalytics>(`/api/admin/analytics/${suffix ? `?${suffix}` : ''}`)
  },
  leaderboard: (period: 'all' | 'week' = 'all') =>
    request<LeaderboardResponse>(`/api/leaderboard/${period === 'week' ? '?period=week' : ''}`),
  practice: () => request<PracticeOverview>('/api/practice/'),
  practiceTask: (id: number) => request<PracticeTaskResponse>(`/api/practice/${id}/`),
  submitPractice: (id: number, code: string, note: string) =>
    post<PracticeTaskResponse>(`/api/practice/${id}/`, { code, note }),
  practiceHint: (id: number) => post<{ task: PracticeTask }>(`/api/practice/${id}/hint/`),
  myProject: () => request<MyProjectResponse>('/api/project/'),
  sendProject: (body: { title: string; description: string; code: string; sample_input: string }) =>
    post<MyProjectResponse>('/api/project/', body),
  gallery: () => request<{ items: FinalProject[] }>('/api/projects/'),
  likeProject: (id: number) => post<{ likes: number; liked: boolean }>(`/api/projects/${id}/like/`),
  adminProjects: (status: string) => request<AdminProjectsResponse>(`/api/admin/projects/?status=${status}`),
  gradeProject: (id: number, body: { status: string; grade?: number; teacher_comment: string }) =>
    post<{ item: FinalProject }>(`/api/admin/projects/${id}/`, body),
  telegramAuth: (data: Record<string, unknown>) =>
    post<{ user: User; created: boolean }>('/api/auth/telegram/', data),
  telegramNotify: (notify: boolean) => post<{ user: User }>('/api/profile/telegram/', { notify }),
  telegramUnlink: () => request<{ user: User }>('/api/profile/telegram/', { method: 'DELETE' }),
  adminPractice: (status: string) =>
    request<AdminPracticeResponse>(`/api/admin/practice/?status=${status}`),
  gradePractice: (id: number, body: { status: string; grade?: number; teacher_comment: string }) =>
    post<{ item: Submission }>(`/api/admin/practice/${id}/`, body),
  announcements: () => request<{ items: Announcement[] }>('/api/announcements/'),
  addAnnouncement: (text: string) => post<{ item: Announcement }>('/api/announcements/', { text }),
  hideAnnouncement: (id: number) => post<{ ok: boolean }>(`/api/announcements/${id}/hide/`),
  videos: () => request<{ items: VideoLesson[] }>('/api/videos/'),
  addVideo: (title: string, url: string) => post<{ item: VideoLesson }>('/api/videos/', { title, url }),
  hideVideo: (id: number) => post<{ ok: boolean }>(`/api/videos/${id}/hide/`),
  certificate: () => request<CertificateResponse>('/api/certificate/'),
  studentProfile: (id: number) => request<StudentProfileResponse>(`/api/students/${id}/`),
  daily: () => request<DailyResponse>('/api/daily/'),
  answerDaily: (answer: string[]) => post<DailyResponse>('/api/daily/', { answer }),
  duels: () => request<DuelsResponse>('/api/duels/'),
  createDuel: (opponent: number) => post<{ duel: Duel }>('/api/duels/', { opponent }),
  duel: (id: number) => request<{ duel: Duel }>(`/api/duels/${id}/`),
  startDuel: (id: number) =>
    post<{ duel: Duel; started_at: string; questions: Question[] }>(`/api/duels/${id}/start/`),
  submitDuel: (id: number, answers: Record<string, string[]>) =>
    post<{ duel: Duel; gamification: Gamification }>(`/api/duels/${id}/submit/`, { answers }),
  declineDuel: (id: number) => post<{ duel: Duel }>(`/api/duels/${id}/decline/`),
  examTickets: () => request<ExamTicketsResponse>('/api/exam-tickets/'),
  changePassword: (old_password: string, new_password: string) =>
    post<{ ok: boolean }>('/api/auth/password/', { old_password, new_password }),
  resetStudentPassword: (id: number) =>
    post<{ username: string; password: string }>(`/api/admin/students/${id}/reset-password/`),
  feedbackList: () => request<FeedbackListResponse>('/api/feedback/'),
  sendFeedback: (body: { category: string; message: string; page?: string; contact?: string }) =>
    post<{ item: FeedbackItem }>('/api/feedback/', body),
  adminFeedback: (status = '') =>
    request<AdminFeedbackResponse>(`/api/admin/feedback/${status ? `?status=${status}` : ''}`),
  updateFeedback: (id: number, body: { reply?: string; status?: string }) =>
    post<{ item: FeedbackItem }>(`/api/admin/feedback/${id}/`, body),
  adminStudent: (id: number) => request<AdminStudentResponse>(`/api/admin/students/${id}/`),
  exportUrl: (params: { q?: string; status?: string } = {}) => {
    const query = new URLSearchParams()
    if (params.q) query.set('q', params.q)
    if (params.status) query.set('status', params.status)
    const suffix = query.toString()
    return `/api/admin/students/export/${suffix ? `?${suffix}` : ''}`
  },
}
