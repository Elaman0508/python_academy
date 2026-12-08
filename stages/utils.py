import random

from .models import StageQuestion, StageResult, StudentProgress

SESSION_PROGRESS_KEY = "stage_progress"
SESSION_ATTEMPT_KEY = "stage_attempt"


def sanitize_progress(data, total):
    data = data if isinstance(data, dict) else {}
    passed = []
    for value in data.get("passed", []) or []:
        try:
            number = int(value)
        except (TypeError, ValueError):
            continue
        if 1 <= number <= total and number not in passed:
            passed.append(number)
    best = {}
    for key, value in (data.get("best", {}) or {}).items():
        try:
            number, score = int(key), int(value)
        except (TypeError, ValueError):
            continue
        if 1 <= number <= total and 0 <= score <= 100:
            best[str(number)] = max(score, best.get(str(number), 0))
    return {"passed": sorted(passed), "best": best}


def merge_progress(first, second, total):
    best = dict(first["best"])
    for key, value in second["best"].items():
        best[key] = max(best.get(key, 0), value)
    combined = {"passed": first["passed"] + second["passed"], "best": best}
    return sanitize_progress(combined, total)


def db_progress(user, total):
    if not user or not user.is_authenticated:
        return {"passed": [], "best": {}}
    record = StudentProgress.objects.filter(user=user).first()
    if not record:
        return {"passed": [], "best": {}}
    return sanitize_progress(
        {"passed": record.passed or [], "best": record.best or {}}, total
    )


def get_progress(request, total=None):
    total = total if total is not None else 0
    local = sanitize_progress(request.session.get(SESSION_PROGRESS_KEY, {}), total)
    progress = merge_progress(local, db_progress(request.user, total), total)
    # The teacher (staff) can open every stage without passing the previous one.
    progress["open_all"] = bool(getattr(request.user, "is_staff", False))
    return progress


def persist_progress(user, progress, total):
    if not user or not user.is_authenticated:
        return None
    clean = sanitize_progress(progress, total)
    record, _ = StudentProgress.objects.update_or_create(
        user=user,
        defaults={"passed": clean["passed"], "best": clean["best"]},
    )
    return record


def record_result(user, stage, result, duration_seconds=None, is_practice=False):
    if not user or not user.is_authenticated:
        return None
    details = [
        {
            "question_id": row["item"]["id"],
            "kind": row["item"]["kind"],
            "text_ru": row["item"]["text_ru"],
            "text_ky": row["item"].get("text_ky", ""),
            "topic": row["item"].get("topic") or stage.title_ru,
            "is_correct": row["is_correct"],
            "selected": row["selected"],
            "correct": row["correct"],
        }
        for row in result.get("details", [])
    ]
    return StageResult.objects.create(
        user=user,
        stage=stage,
        score=result["score"],
        correct=result["correct"],
        total=result["total"],
        passed=result["passed"] and not is_practice,
        details=details,
        duration_seconds=duration_seconds,
        is_practice=is_practice,
    )


def is_unlocked(progress, order):
    return progress.get("open_all") or order == 1 or (order - 1) in progress["passed"]


def pick_questions(request, stage):
    bank = list(StageQuestion.objects.filter(stage=stage, is_active=True))
    count = min(stage.questions_per_attempt, len(bank))
    seen_key = f"stage_seen_{stage.pk}"
    seen = set(request.session.get(seen_key, []))
    unseen = [question for question in bank if question.pk not in seen]
    if len(unseen) < count:
        unseen = bank
        seen = set()
    chosen = random.SystemRandom().sample(unseen, count)
    request.session[seen_key] = sorted(seen | {question.pk for question in chosen})
    questions = [question.snapshot(shuffle=True) for question in chosen]
    random.SystemRandom().shuffle(questions)
    return questions


def save_progress(request, data, total):
    progress = sanitize_progress(data, total)
    request.session[SESSION_PROGRESS_KEY] = progress
    return progress
