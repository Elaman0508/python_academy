from datetime import timedelta

from django.utils import timezone

from .models import StageResult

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
    first_clears = len({item["stage_id"] for item in results if item["passed"]})
    xp = sum(
        item["correct"] * XP_PER_CORRECT
        + (XP_PASS_BONUS if item["passed"] else 0)
        + item["score"] * XP_PER_SCORE_POINT
        for item in results
    ) + first_clears * XP_FIRST_CLEAR_BONUS
    level = xp // XP_PER_LEVEL + 1
    level_xp = xp % XP_PER_LEVEL
    streak = calculate_streak(results)
    return {
        "xp": xp,
        "level": level,
        "level_name": LEVEL_NAMES[min(level - 1, len(LEVEL_NAMES) - 1)],
        "level_xp": level_xp,
        "xp_to_next": XP_PER_LEVEL,
        "level_progress": round(level_xp / XP_PER_LEVEL * 100),
        "streak": streak,
        "badges": calculate_badges(results, streak, passed_count),
    }
