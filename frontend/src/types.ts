export type Lang = 'ru' | 'ky'

export interface Rank {
  code: string
  name: string
  division: string
  title: string
}

export interface Badge {
  code: string
  name: string
  hint: string
  tier: number
  tier_name: string
  value: number
  goal: number
  goals: number[]
  earned: boolean
  maxed: boolean
}

export interface Gamification {
  xp: number
  level: number
  level_name: string
  level_xp: number
  xp_to_next: number
  level_progress: number
  streak: number
  best_streak?: number
  active_today?: boolean
  week?: { date: string; active: boolean }[]
  rank: Rank
  next_rank?: string
  badges: Badge[]
}

export interface User {
  id: number | null
  username: string
  display_name: string
  first_name: string
  last_name: string
  bio: string
  avatar_url: string | null
  email: string
  is_staff: boolean
  is_authenticated: boolean
  has_password?: boolean
  telegram?: { linked: boolean; username: string; notify: boolean }
}

export interface Bootstrap {
  user: User
  gamification: Gamification
  lang: Lang
  site: {
    title: string
    tagline: string
    total_stages: number
  }
  feedback_new: number
  duels_my_turn: number
  practice: { pending: number; returned: number }
  telegram_bot?: string
}

export interface StageSummary {
  id: number
  order: number
  slug: string
  title: string
  title_ru: string
  description: string
  icon: string
  status: 'passed' | 'locked' | 'in_progress' | 'available'
  unlocked: boolean
  passed: boolean
  best: number | null
  attempts: number
  questions: number
  pass_percent: number
}

export interface StagesResponse {
  stages: StageSummary[]
  progress: {
    percent: number
    passed: number
    total: number
    average: number
    attempts: number
    bank_total: number
  }
  lang: Lang
  user: User
  gamification: Gamification
}

export interface Assignment {
  id: number
  order: number
  title: string
  description: string
  hint?: string
  answer?: string
}

export interface ResultItem {
  id: number
  stage: string
  stage_slug: string
  score: number
  passed: boolean
  is_practice: boolean
  duration_seconds: number | null
  duration: string
  created_at: string
  username?: string | null
}

export interface WeakTopic {
  topic: string
  stage: string
  stage_slug: string
  attempts: number
  correct: number
  correct_rate: number
}

export interface StageDetail {
  stage: StageSummary & {
    lesson: string
    code: string
    output: string
    questions_per_attempt: number
  }
  assignments: Assignment[]
  results: ResultItem[]
  next: { slug: string; title: string } | null
  lang: Lang
}

export interface QuestionOption {
  key: string
  label: string
}

export interface Question {
  id: number
  kind: 'single' | 'multiple' | 'output' | 'debug'
  text: string
  code: string
  options: QuestionOption[]
  correct?: string[]
  explanation?: string
  selected?: string[]
  is_correct?: boolean
}

export interface Attempt {
  slug: string
  title: string
  pass_percent: number
  mode?: 'full' | 'practice'
  topic?: string
  questions: Question[]
}

export interface TestResult {
  score: number
  correct: number
  total: number
  passed: boolean
  is_practice: boolean
  duration_seconds: number | null
  duration: string
  details: Question[]
}

export interface SubmitResponse {
  result: TestResult
  progress: { passed: number; total: number }
  earned_xp: number
  gamification: Gamification
  next: { slug: string; title: string } | null
}

export interface ProgressResponse {
  stages: (StageSummary & { last: { score: number; created_at: string } | null })[]
  stats: {
    percent: number
    passed: number
    total: number
    average: number
    attempts: number
    bank_total: number
  }
  weak_topics: WeakTopic[]
  recent: ResultItem[]
  user: User
  gamification: Gamification
  lang: Lang
}

export interface AdminKpis {
  students: number
  new: number
  active: number
  stalled: number
  completed: number
  new_week: number
  stages: number
  attempts: number
  pass_rate: number
  average_score: number
  average_duration: number
  avg_progress: number
}

export interface StudentRow {
  id: number
  username: string
  email: string
  display_name: string
  avatar_url: string | null
  date_joined: string
  status: string
  status_label: string
  passed_count: number
  percent: number
  average: number
  attempts: number
  passed_attempts: number
  updated_at: string | null
  last_attempt: {
    stage: string
    score: number
    passed: boolean
    created_at: string
  } | null
}

export interface AdminAnalytics {
  kpis: AdminKpis
  activity: { label: string; count: number }[]
  scores: { label: string; count: number }[]
  stages: {
    order: number
    title: string
    attempts: number
    pass_rate: number
    average: number
    coverage: number
  }[]
  top: StudentRow[]
  hard_questions: {
    question_id: number
    text: string
    stage: string
    attempts: number
    correct: number
    correct_rate: number
  }[]
  weak_topics: WeakTopic[]
  recent: ResultItem[]
  students: StudentRow[]
  filters: { q: string; status: string }
}

export interface AdminStudentResponse {
  student: StudentRow
  stages: {
    order: number
    slug: string
    title: string
    passed: boolean
    best: number | null
    attempts: number
  }[]
  weak_topics: WeakTopic[]
  results: ResultItem[]
}

export type FeedbackStatus = 'new' | 'answered' | 'closed'

export interface FeedbackItem {
  id: number
  category: string
  category_label: string
  message: string
  page: string
  status: FeedbackStatus
  status_label: string
  reply: string
  created_at: string
  updated_at: string
  user?: { id: number; username: string; display_name: string } | null
  contact?: string
}

export interface Option {
  value: string
  label: string
}

export interface FeedbackListResponse {
  items: FeedbackItem[]
  categories: Option[]
}

export interface AdminFeedbackResponse {
  items: FeedbackItem[]
  counts: Record<FeedbackStatus, number>
  statuses: Option[]
}

export interface LeaderRow {
  place: number
  rank: Rank
  user_id?: number
  username: string
  display_name: string
  avatar_url: string | null
  xp: number
  total_xp: number
  level: number
  level_name: string
  passed: number
  streak: number
  is_me: boolean
  challenge_id: number
  badges: { code: string; name: string; tier: number }[]
}

export interface LeaderboardResponse {
  period: 'all' | 'week'
  rows: LeaderRow[]
  me: LeaderRow | null
  total: number
}

export interface ExamTicket {
  number: number
  questions: string[]
}

export interface ExamTicketsResponse {
  title: string
  description: string
  note: string
  tickets: ExamTicket[]
}

export interface DailyResponse {
  date: string
  stage: string
  question: Question
  answer: { selected: string[]; is_correct: boolean; xp: number } | null
  stats: { answers: number; correct_percent: number }
  xp: { correct: number; wrong: number }
  gamification?: Gamification
}

export interface DuelSide {
  started: boolean
  finished: boolean
  correct: number | null
  seconds: number | null
  duration: string | null
}

export interface Duel {
  id: number
  role: 'challenger' | 'opponent'
  status: 'pending' | 'finished' | 'declined' | 'expired'
  status_label: string
  stage: string
  total: number
  created_at: string
  expires_at: string
  rival: { display_name: string; username: string; avatar_url: string | null }
  me: DuelSide
  them: DuelSide
  outcome: 'win' | 'loss' | 'draw' | null
  xp: number
  can_play: boolean
  can_decline: boolean
  review?: Question[]
}

export interface DuelsResponse {
  active: Duel[]
  history: Duel[]
  wins: number
  xp: { played: number; win: number; draw: number }
}

export interface StudentProfileResponse {
  student: {
    id: number
    display_name: string
    username: string
    avatar_url: string | null
    bio: string
    joined: string
    is_me: boolean
    is_staff: boolean
  }
  gamification: Gamification
  stages: { order: number; title: string; passed: boolean; best: number | null }[]
  duels: {
    played: number
    wins: number
    draws: number
    losses: number
    recent: {
      rival: { display_name: string; username: string; avatar_url: string | null }
      outcome: 'win' | 'loss' | 'draw'
      score: string
      date: string
    }[]
  }
  can_challenge: boolean
}

export interface Submission {
  id: number
  status: 'submitted' | 'accepted' | 'returned'
  status_label: string
  grade: number | null
  teacher_comment: string
  note: string
  attempts: number
  submitted_at: string
  graded_at: string | null
  xp: number
  code?: string
  hint_used?: boolean
}

export interface PracticeTask {
  id: number
  order: number
  title: string
  description: string
  is_project: boolean
  checks: TaskChecks
  submission: Submission | null
  has_hint?: boolean
  hint_used?: boolean
  max_grade?: number
  hint?: string
  answer?: string
}

export interface PracticeOverview {
  stages: { order: number; slug: string; title: string; unlocked: boolean; tasks: PracticeTask[] }[]
  summary: { total: number; accepted: number; submitted: number; returned: number }
  xp: Record<string, number>
}

export interface PracticeTaskResponse {
  task: PracticeTask
  stage: { order: number; slug: string; title: string }
  unlocked: boolean
}

export interface AdminPracticeItem extends Submission {
  student: { id: number; display_name: string; username: string; avatar_url: string | null }
  task: PracticeTask
  stage: { order: number; title: string }
}

export interface AdminPracticeResponse {
  items: AdminPracticeItem[]
  counts: { submitted: number; accepted: number; returned: number }
  status: string
  projects_pending?: number
}

export interface ProjectAuthor {
  id: number
  display_name: string
  username: string
  avatar_url: string | null
}

export interface FinalProject {
  id: number
  title: string
  description: string
  code: string
  sample_input: string
  author: ProjectAuthor
  likes: number
  liked: boolean
  graded_at: string | null
  status?: 'submitted' | 'accepted' | 'returned'
  status_label?: string
  grade?: number | null
  teacher_comment?: string
  attempts?: number
  submitted_at?: string
  xp?: number
}

export interface MyProjectResponse {
  unlocked: boolean
  project: FinalProject | null
  xp: Record<string, number>
}

export interface AdminProjectsResponse {
  items: FinalProject[]
  counts: { submitted: number; accepted: number; returned: number }
  status: string
}

export interface VideoLesson {
  id: number
  title: string
  youtube_id: string
}

export interface Announcement {
  id: number
  text: string
  created_at: string
  author: string
}

export interface CertificateResponse {
  eligible: boolean
  passed?: number
  total?: number
  number?: string
  name?: string
  completed_at?: string
  stages?: number
  average?: number
  practice?: number
  rank?: string
  xp?: number
}

export interface TaskChecks {
  manual?: boolean
  code?: string[]
  cases?: Record<string, unknown>[]
}

export interface CheckProblem {
  kind: 'input' | 'error' | 'output' | 'missing' | 'absent' | 'lines' | 'file_missing' | 'file_text' | 'code' | 'timeout' | 'load'
  detail?: string
}

export interface CheckResult {
  manual: boolean
  passed: boolean | null
  cases: { input: string[]; output: string; ok: boolean; problems: CheckProblem[] }[]
  problems: CheckProblem[]
}
