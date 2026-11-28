import random

from .models import ExamAttempt, ExamQuestion


def passed_level(student, level):
    return ExamAttempt.objects.filter(student=student, level=level, passed=True).exists()


def is_unlocked(student, level):
    if not student or not getattr(student, "is_authenticated", False):
        return False
    previous = level.unlock_after
    return True if previous is None else passed_level(student, previous)


def best_score(student, level):
    scores = ExamAttempt.objects.filter(
        student=student, level=level, finished_at__isnull=False
    ).values_list("score", flat=True)
    return max(scores, default=None)


def pick_questions(student, level):
    seen = set()
    for attempt in ExamAttempt.objects.filter(student=student, level=level).only("questions"):
        seen.update(attempt.question_ids())
    bank = list(ExamQuestion.objects.filter(level=level, is_active=True))
    unseen = [question for question in bank if question.pk not in seen]
    if len(unseen) < level.questions_per_attempt:
        unseen = bank
    count = min(level.questions_per_attempt, len(unseen))
    chosen = random.SystemRandom().sample(unseen, count)
    return [question.snapshot() for question in chosen]
