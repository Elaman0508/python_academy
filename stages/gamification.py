from datetime import timedelta

from django.utils import timezone

from .models import StageResult, StudentProgress

XP_PER_CORRECT = 10
XP_PER_SCORE_POINT = 1
XP_PASS_BONUS = 100
XP_FIRST_CLEAR_BONUS = 150
XP_PER_LEVEL = 500

LEVEL_NAMES = [
    "Новичок",
    "Ученик",
    "Практик",
    "Разработчик",
    "Инженер",
    "Ментор",
]


def value(item, key):
    return item[key] if isinstance(item, dict) else getattr(item, key)


def calculate_streak(results):
    dates = sorted({timezone.localdate(value(item, "created_at")) for item in results}, reverse=True)
    if not dates:
        return 0
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    cursor = today if today in dates else yesterday if yesterday in dates else None
    if cursor is None:
        return 0
    streak = 0
    while cursor in dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def xp_for_attempt(result, first_clear=False):
    return (
        result["correct"] * XP_PER_CORRECT
        + result["score"] * XP_PER_SCORE_POINT
        + (XP_PASS_BONUS if result["passed"] else 0)
        + (XP_FIRST_CLEAR_BONUS if first_clear else 0)
    )


def total_xp(results):
    """XP for a list of graded (non-practice) result rows, as dicts."""
    first_clears = len({item["stage_id"] for item in results if item["passed"]})
    return sum(
        item["correct"] * XP_PER_CORRECT
        + (XP_PASS_BONUS if item["passed"] else 0)
        + item["score"] * XP_PER_SCORE_POINT
        for item in results
    ) + first_clears * XP_FIRST_CLEAR_BONUS


def level_name(level):
    return LEVEL_NAMES[min(level - 1, len(LEVEL_NAMES) - 1)]


def leaderboard(period="all", limit=50, current_user=None):
    """Rank students (staff excluded) by XP, all time or earned in the last 7 days."""
    rows = StageResult.objects.filter(is_practice=False, user__is_staff=False).values(
        "user_id", "user__username", "user__first_name", "user__last_name",
        "user__profile__avatar_key",
        "score", "correct", "passed", "stage_id", "created_at",
    )
    by_user = {}
    for row in rows:
        by_user.setdefault(row["user_id"], []).append(row)
    week_ago = timezone.now() - timedelta(days=7)
    passed_counts = {
        item["user_id"]: len(item["passed"] or [])
        for item in StudentProgress.objects.filter(user_id__in=by_user).values("user_id", "passed")
    }
    board = []
    for user_id, results in by_user.items():
        all_xp = total_xp(results)
        if period == "week":
            # XP earned this week = total now minus total before the week started.
            score_xp = all_xp - total_xp([r for r in results if r["created_at"] < week_ago])
        else:
            score_xp = all_xp
        if score_xp <= 0:
            continue
        first = results[0]
        name = f'{first["user__first_name"]} {first["user__last_name"]}'.strip()
        level = all_xp // XP_PER_LEVEL + 1
        board.append({
            "user_id": user_id,
            "username": first["user__username"],
            "display_name": name or first["user__username"],
            "avatar_url": (
                f'/api/avatars/{first["user__profile__avatar_key"]}/'
                if first["user__profile__avatar_key"] else None
            ),
            "xp": score_xp,
            "total_xp": all_xp,
            "level": level,
            "level_name": level_name(level),
            "passed": passed_counts.get(user_id, 0),
            "streak": calculate_streak(results),
        })
    board.sort(key=lambda row: (-row["xp"], -row["passed"], row["username"]))
    for index, row in enumerate(board, start=1):
        row["rank"] = index
    me = None
    if current_user is not None and current_user.is_authenticated:
        me = next((row for row in board if row["user_id"] == current_user.pk), None)
    return {"rows": board[:limit], "me": me, "total": len(board)}


def calculate_badges(results, streak, passed_count):
    badges = []
    if results:
        badges.append({"name": "Первый тест", "hint": "Пройдена первая попытка", "icon": "01"})
    if any(value(item, "passed") for item in results):
        badges.append({"name": "Этап сдан", "hint": "Первый этап пройден", "icon": "✓"})
    if streak >= 3:
        badges.append({"name": "Серия 3 дней", "hint": "Занимаетесь без перерывов", "icon": "3"})
    if streak >= 7:
        badges.append({"name": "Неделя подряд", "hint": "Сильная дисциплина", "icon": "7"})
    if passed_count >= 7:
        badges.append({"name": "Полпути", "hint": "Пройдено 7 этапов", "icon": "50"})
    if passed_count >= 13:
        badges.append({"name": "Финишёр", "hint": "Все этапы пройдены", "icon": "13"})
    return badges


def summarize_user(user, passed_count=0):
    empty = {
        "xp": 0,
        "level": 1,
        "level_name": LEVEL_NAMES[0],
        "level_xp": 0,
        "xp_to_next": XP_PER_LEVEL,
        "level_progress": 0,
        "streak": 0,
        "badges": [],
    }
    if not user or not user.is_authenticated:
        return empty

    results = list(
        StageResult.objects.filter(user=user, is_practice=False).values(
            "score", "correct", "passed", "stage_id", "created_at"
        )
    )
    xp = total_xp(results)
    level = xp // XP_PER_LEVEL + 1
    level_xp = xp % XP_PER_LEVEL
    streak = calculate_streak(results)
    return {
        "xp": xp,
        "level": level,
        "level_name": level_name(level),
        "level_xp": level_xp,
        "xp_to_next": XP_PER_LEVEL,
        "level_progress": round(level_xp / XP_PER_LEVEL * 100),
        "streak": streak,
        "badges": calculate_badges(results, streak, passed_count),
    }
