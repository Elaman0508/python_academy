import type { Submission } from '../types'

export default function SubmissionBadge({ submission }: { submission: Submission | null }) {
  if (!submission) return <span className="sub-badge none">Не отправлено</span>
  if (submission.status === 'accepted') {
    return <span className="sub-badge accepted">Оценка {submission.grade} · +{submission.xp} XP</span>
  }
  if (submission.status === 'returned') return <span className="sub-badge returned">На доработку</span>
  return <span className="sub-badge submitted">На проверке</span>
}
