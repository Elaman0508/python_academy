from .models import Stage
from .utils import (
    SESSION_ATTEMPT_KEY,
    get_progress,
    persist_progress,
    record_result,
    save_progress,
)


def grade_attempt(attempt, stage, answers):
    details = []
    for item in attempt["questions"]:
        question_id = str(item["id"])
        selected = sorted(set(answers.get(question_id, [])))
        correct = sorted(item["correct"])
        details.append({
            "item": item,
            "selected": selected,
            "correct": correct,
            "is_correct": selected == correct,
        })
    correct_count = sum(1 for row in details if row["is_correct"])
    total = len(details)
    score = round(correct_count / total * 100) if total else 0
    return {
        "score": score,
        "correct": correct_count,
        "total": total,
        "passed": score >= stage.pass_percent,
        "details": details,
    }


def complete_attempt(request, stage, result, duration_seconds=None, is_practice=False):
    request.session[SESSION_ATTEMPT_KEY]["finished"] = True
    request.session[f"stage_result_{stage.pk}"] = {**result, "is_practice": is_practice}
    total_stages = Stage.objects.filter(is_active=True).count()
    progress = get_progress(request, total_stages)
    if not is_practice:
        if result["passed"] and stage.order not in progress["passed"]:
            progress["passed"].append(stage.order)
        stage_key = str(stage.order)
        progress["best"][stage_key] = max(progress["best"].get(stage_key, 0), result["score"])
        save_progress(request, progress, total_stages)
        persist_progress(request.user, progress, total_stages)
    record_result(request.user, stage, result, duration_seconds, is_practice)
    request.session.modified = True
    return progress
