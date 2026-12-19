import csv
from collections import Counter
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone

from .models import Profile, Stage, StageQuestion, StageResult, StudentProgress

HARD_MIN_ATTEMPTS = 5
HARD_MAX_RATE = 60


def avatar_url_for(user):
    try:
        return user.profile.avatar_url
    except Profile.DoesNotExist:
        return None


def format_duration(seconds):
    if seconds is None:
        return ""
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def topic_stats(results, limit=10):
    stats = {}
    for item in results:
        for row in getattr(item, "details", None) or []:
            topic = row.get("topic") or item.stage.title("ru")
            stat = stats.setdefault(topic, {
                "topic": topic,
                "stage": item.stage.title("ru"),
                "stage_slug": item.stage.slug,
                "attempts": 0,
                "correct": 0,
            })
            stat["attempts"] += 1
            stat["correct"] += int(bool(row.get("is_correct")))
    for stat in stats.values():
        stat["correct_rate"] = round(stat["correct"] / stat["attempts"] * 100) if stat["attempts"] else 0
    weak = sorted(stats.values(), key=lambda row: (row["correct_rate"], -row["attempts"]))
    return weak[:limit]


def build_rows(users, stages, progress_map, results_by_user, now):
    total_stages = len(stages) or 1
    week_ago = now - timedelta(days=7)
    rows = []
    for user in users:
        progress = progress_map.get(user.pk)
        passed = set(progress.passed or []) if progress else set()
        best = (progress.best or {}) if progress else {}
        results = [
            item for item in results_by_user.get(user.pk, [])
            if not getattr(item, "is_practice", False)
        ]
        scores = [int(value) for value in best.values() if str(value).isdigit()]
        percent = round(len(passed) / total_stages * 100)
        last = results[0] if results else None

        if percent >= 100:
            status, status_label = "completed", "Завершил"
        elif not results:
            status, status_label = "new", "Новичок"
        elif last and last.created_at >= week_ago:
            status, status_label = "active", "Учится"
        else:
            status, status_label = "stalled", "Застрял"

        rows.append({
            "user": user,
            "passed_count": len(passed),
            "percent": percent,
            "average": round(sum(scores) / len(scores)) if scores else 0,
            "attempts": len(results),
        "passed_attempts": sum(1 for item in results if item.passed),
        "average_duration": round(
            sum(item.duration_seconds for item in results if item.duration_seconds is not None)
            / len([item for item in results if item.duration_seconds is not None])
        ) if any(item.duration_seconds is not None for item in results) else 0,
        "last": last,
            "updated_at": progress.updated_at if progress else None,
            "status": status,
            "status_label": status_label,
        })
    return rows


def load_students(request):
    users = (
        get_user_model().objects.filter(is_active=True, is_staff=False)
        .select_related("profile").order_by("date_joined")
    )
    query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "").strip()
    if query:
        users = users.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )
    users = list(users)
    stages = list(Stage.objects.filter(is_active=True))
    progress_map = {
        item.user_id: item
        for item in StudentProgress.objects.filter(user_id__in=[user.pk for user in users])
    }
    results = list(
        StageResult.objects.filter(user_id__in=[user.pk for user in users])
        .select_related("stage", "user")
        .order_by("-created_at", "-id")
    )
    results_by_user = {}
    for item in results:
        results_by_user.setdefault(item.user_id, []).append(item)
    all_rows = build_rows(users, stages, progress_map, results_by_user, timezone.now())
    rows = [row for row in all_rows if not status_filter or row["status"] == status_filter]
    return users, stages, results, all_rows, rows, query, status_filter


def analytics(stages, results, all_rows, now):
    results = [item for item in results if not getattr(item, "is_practice", False)]
    student_count = len(all_rows)
    activity_counts = Counter(item.created_at.date() for item in results)
    activity = []
    for offset in range(6, -1, -1):
        day = now.date() - timedelta(days=offset)
        activity.append({"label": day.strftime("%d.%m"), "count": activity_counts.get(day, 0)})

    buckets = [
        ("90–100%", 90, 101),
        ("80–89%", 80, 90),
        ("70–79%", 70, 80),
        ("50–69%", 50, 70),
        ("0–49%", 0, 50),
    ]
    scores = []
    for label, low, high in buckets:
        scores.append({
            "label": label,
            "count": sum(1 for item in results if low <= item.score < high),
        })

    stage_stats = []
    for stage in stages:
        stage_results = [item for item in results if item.stage_id == stage.pk]
        passed_results = [item for item in stage_results if item.passed]
        unique_passed = len({item.user_id for item in passed_results})
        stage_stats.append({
            "stage": stage,
            "attempts": len(stage_results),
            "pass_rate": round(len(passed_results) / len(stage_results) * 100) if stage_results else 0,
            "average": round(sum(item.score for item in stage_results) / len(stage_results)) if stage_results else 0,
            "coverage": round(unique_passed / student_count * 100) if student_count else 0,
            "unique_passed": unique_passed,
        })

    question_stats = {}
    for item in results:
        for row in getattr(item, "details", None) or []:
            question_id = row.get("question_id")
            if not question_id:
                continue
            stat = question_stats.setdefault(question_id, {
                "question_id": question_id,
                "text": row.get("text_ru") or row.get("text_ky") or "Вопрос",
                "stage": item.stage.title("ru"),
                "attempts": 0,
                "correct": 0,
            })
            stat["attempts"] += 1
            stat["correct"] += int(bool(row.get("is_correct")))
    # Questions removed from the bank stay in old answers; hide them here.
    active_ids = set(
        StageQuestion.objects.filter(pk__in=question_stats, is_active=True).values_list("pk", flat=True)
    )
    hard_questions = []
    for stat in question_stats.values():
        if stat["question_id"] not in active_ids:
            continue
        stat["correct_rate"] = round(stat["correct"] / stat["attempts"] * 100)
        # One unlucky answer does not make a question hard.
        if stat["attempts"] >= HARD_MIN_ATTEMPTS and stat["correct_rate"] < HARD_MAX_RATE:
            hard_questions.append(stat)
    hard_questions.sort(key=lambda row: (row["correct_rate"], -row["attempts"]))
    hard_questions = hard_questions[:10]

    statuses = Counter(row["status"] for row in all_rows)
    attempts = len(results)
    passed_attempts = sum(1 for item in results if item.passed)
    average_score = round(sum(item.score for item in results) / attempts) if attempts else 0
    return {
        "activity": activity,
        "scores": scores,
        "stage_stats": stage_stats,
        "hard_questions": hard_questions,
        "weak_topics": topic_stats(results, 5),
        "top": sorted(all_rows, key=lambda row: (row["percent"], row["average"], row["attempts"]), reverse=True)[:5],
        "recent": results[:8],
        "kpis": {
            "students": student_count,
            "new": statuses.get("new", 0),
            "active": statuses.get("active", 0),
            "stalled": statuses.get("stalled", 0),
            "completed": statuses.get("completed", 0),
            "new_week": sum(
                1 for row in all_rows
                if row["user"].date_joined >= now - timedelta(days=7)
            ),
            "stages": len(stages),
            "attempts": attempts,
            "pass_rate": round(passed_attempts / attempts * 100) if attempts else 0,
            "average_score": average_score,
            "average_duration": round(
                sum(item.duration_seconds for item in results if item.duration_seconds is not None)
                / len([item for item in results if item.duration_seconds is not None])
            ) if any(item.duration_seconds is not None for item in results) else 0,
            "avg_progress": round(sum(row["percent"] for row in all_rows) / student_count) if student_count else 0,
        },
    }


def serialize_row(row):
    return {
        "id": row["user"].pk,
        "username": row["user"].username,
        "email": row["user"].email,
        "display_name": row["user"].get_full_name() or row["user"].username,
        "avatar_url": avatar_url_for(row["user"]),
        "date_joined": row["user"].date_joined.isoformat(),
        "status": row["status"],
        "status_label": row["status_label"],
        "passed_count": row["passed_count"],
        "percent": row["percent"],
        "average": row["average"],
        "attempts": row["attempts"],
        "passed_attempts": row["passed_attempts"],
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        "last_attempt": (
            {
                "stage": row["last"].stage.title("ru"),
                "score": row["last"].score,
                "passed": row["last"].passed,
                "created_at": row["last"].created_at.isoformat(),
            }
            if row["last"] else None
        ),
    }


def serialize_result(item):
    return {
        "id": item.pk,
        "stage": item.stage.title("ru"),
        "stage_slug": item.stage.slug,
        "score": item.score,
        "passed": item.passed,
        "is_practice": item.is_practice,
        "duration_seconds": item.duration_seconds,
        "duration": format_duration(item.duration_seconds),
        "created_at": item.created_at.isoformat(),
        "username": item.user.username if hasattr(item, "user") else None,
    }


def export_csv(rows):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="students-progress.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow([
        "Ученик", "Email", "Пройдено", "Процент", "Средний балл",
        "Попыток", "Сдано попыток", "Среднее время, сек", "Статус", "Последняя попытка",
    ])
    for row in rows:
        writer.writerow([
            row["user"].username,
            row["user"].email,
            row["passed_count"],
            row["percent"],
            row["average"],
            row["attempts"],
            row["passed_attempts"],
            row["average_duration"],
            row["status_label"],
            row["last"].created_at.strftime("%d.%m.%Y %H:%M") if row["last"] else "",
        ])
    return response
