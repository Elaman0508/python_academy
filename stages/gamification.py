from datetime import timedelta

from django.utils import timezone

from django.contrib.auth import get_user_model
from django.db.models import Q

from .models import DailyAnswer, Duel, StageResult, StudentProgress

XP_PER_CORRECT = 10
XP_PER_SCORE_POINT = 1
XP_PASS_BONUS = 100
XP_FIRST_CLEAR_BONUS = 150
XP_PER_LEVEL = 500
XP_DAILY_CORRECT = 20
XP_DAILY_WRONG = 5
XP_DUEL_PLAYED = 10
XP_DUEL_WIN = 50
XP_DUEL_DRAW = 25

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


RESULT_FIELDS = ("score", "correct", "passed", "stage_id", "created_at", "duration_seconds")


def collect_activity(user_ids):
    """Bonus XP events (daily question, duels) and counters per user id."""
    events = {uid: [] for uid in user_ids}
    stats = {uid: {"daily_correct": 0, "duels": 0, "duel_wins": 0} for uid in user_ids}
    for row in DailyAnswer.objects.filter(user_id__in=user_ids).values(
        "user_id", "is_correct", "created_at"
    ):
        events[row["user_id"]].append({
            "created_at": row["created_at"],
            "xp": XP_DAILY_CORRECT if row["is_correct"] else XP_DAILY_WRONG,
        })
        if row["is_correct"]:
            stats[row["user_id"]]["daily_correct"] += 1
    duels = Duel.objects.filter(status="finished").filter(
        Q(challenger_id__in=user_ids) | Q(opponent_id__in=user_ids)
    ).values("challenger_id", "opponent_id", "winner_id", "finished_at")
    for duel in duels:
        for uid in (duel["challenger_id"], duel["opponent_id"]):
            if uid not in events:
                continue
            if duel["winner_id"] is None:
                bonus = XP_DUEL_DRAW
            else:
                bonus = XP_DUEL_WIN if duel["winner_id"] == uid else 0
            events[uid].append({"created_at": duel["finished_at"], "xp": XP_DUEL_PLAYED + bonus})
            stats[uid]["duels"] += 1
            if duel["winner_id"] == uid:
                stats[uid]["duel_wins"] += 1
    return events, stats


BADGES = [
    ("first_test", "🚀", "Первый тест", "Пройдите первый тест"),
    ("stage_passed", "✅", "Этап сдан", "Сдайте любой этап"),
    ("perfect", "💯", "Отличник", "Наберите 100% в тесте этапа"),
    ("first_try", "🎯", "С первой попытки", "Сдайте этап с первой попытки"),
    ("speed", "⚡", "Молния", "Сдайте этап быстрее чем за 5 минут"),
    ("early_bird", "🐦", "Ранняя пташка", "Пройдите тест до 8 утра"),
    ("night_owl", "🦉", "Ночная сова", "Пройдите тест после 22:00"),
    ("streak3", "🔥", "Серия 3 дня", "Занимайтесь 3 дня подряд"),
    ("streak7", "🏆", "Неделя подряд", "Занимайтесь 7 дней подряд"),
    ("daily5", "❓", "Знаток дня", "5 правильных ответов на вопрос дня"),
    ("duelist", "⚔️", "Дуэлянт", "Проведите первую дуэль"),
    ("duel_champion", "👑", "Чемпион дуэлей", "Победите в 5 дуэлях"),
    ("half", "🧭", "Полпути", "Сдайте 7 этапов"),
    ("finisher", "🎓", "Финишёр", "Сдайте все 13 этапов"),
]


def earned_badge_codes(results, streak, passed_count, stats):
    earned = set()
    if results:
        earned.add("first_test")
    if any(value(item, "passed") for item in results):
        earned.add("stage_passed")
    if any(value(item, "score") == 100 for item in results):
        earned.add("perfect")
    first_attempt = {}
    for item in sorted(results, key=lambda row: value(row, "created_at")):
        first_attempt.setdefault(value(item, "stage_id"), item)
    if any(value(item, "passed") for item in first_attempt.values()):
        earned.add("first_try")
    for item in results:
        seconds = value(item, "duration_seconds")
        if value(item, "passed") and seconds is not None and seconds < 300:
            earned.add("speed")
        hour = timezone.localtime(value(item, "created_at")).hour
        if 5 <= hour < 8:
            earned.add("early_bird")
        if hour >= 22 or hour < 5:
            earned.add("night_owl")
    if streak >= 3:
        earned.add("streak3")
    if streak >= 7:
        earned.add("streak7")
    if stats.get("daily_correct", 0) >= 5:
        earned.add("daily5")
    if stats.get("duels", 0) >= 1:
        earned.add("duelist")
    if stats.get("duel_wins", 0) >= 5:
        earned.add("duel_champion")
    if passed_count >= 7:
        earned.add("half")
    if passed_count >= 13:
        earned.add("finisher")
    return earned


def calculate_badges(results, streak, passed_count, stats=None):
    earned = earned_badge_codes(results, streak, passed_count, stats or {})
    return [
        {"code": code, "icon": icon, "name": name, "hint": hint, "earned": code in earned}
        for code, icon, name, hint in BADGES
    ]


def leaderboard(period="all", limit=50, current_user=None):
    """Rank students (staff excluded) by XP, all time or earned in the last 7 days."""
    by_user = {}
    for row in StageResult.objects.filter(is_practice=False, user__is_staff=False).values(
        "user_id", *RESULT_FIELDS
    ):
        by_user.setdefault(row["user_id"], []).append(row)
    users = {
        user.pk: user
        for user in get_user_model().objects.filter(is_staff=False, is_active=True)
        .select_related("profile")
    }
    events, stats = collect_activity(list(users))
    active_ids = [uid for uid in users if by_user.get(uid) or events.get(uid)]
    week_ago = timezone.now() - timedelta(days=7)
    passed_counts = {
        item["user_id"]: len(item["passed"] or [])
        for item in StudentProgress.objects.filter(user_id__in=active_ids).values("user_id", "passed")
    }
    board = []
    for user_id in active_ids:
        user = users[user_id]
        results = by_user.get(user_id, [])
        bonus = events.get(user_id, [])
        all_xp = total_xp(results) + sum(item["xp"] for item in bonus)
        if period == "week":
            # XP earned this week = total now minus total before the week started.
            before = total_xp([r for r in results if r["created_at"] < week_ago]) + sum(
                item["xp"] for item in bonus if item["created_at"] < week_ago
            )
            score_xp = all_xp - before
        else:
            score_xp = all_xp
        if score_xp <= 0:
            continue
        level = all_xp // XP_PER_LEVEL + 1
        streak = calculate_streak(results + bonus)
        passed = passed_counts.get(user_id, 0)
        badges = [b for b in calculate_badges(results, streak, passed, stats[user_id]) if b["earned"]]
        avatar_key = user.profile.avatar_key if hasattr(user, "profile") else ""
        board.append({
            "user_id": user_id,
            "challenge_id": user_id,
            "username": user.username,
            "display_name": user.get_full_name() or user.username,
            "avatar_url": f"/api/avatars/{avatar_key}/" if avatar_key else None,
            "xp": score_xp,
            "total_xp": all_xp,
            "level": level,
            "level_name": level_name(level),
            "passed": passed,
            "streak": streak,
            "badges": [{"icon": b["icon"], "name": b["name"]} for b in badges],
        })
    board.sort(key=lambda row: (-row["xp"], -row["passed"], row["username"]))
    for index, row in enumerate(board, start=1):
        row["rank"] = index
    me = None
    if current_user is not None and current_user.is_authenticated:
        me = next((row for row in board if row["user_id"] == current_user.pk), None)
    return {"rows": board[:limit], "me": me, "total": len(board)}


def summarize_user(user, passed_count=None):
    empty = {
        "xp": 0,
        "level": 1,
        "level_name": LEVEL_NAMES[0],
        "level_xp": 0,
        "xp_to_next": XP_PER_LEVEL,
        "level_progress": 0,
        "streak": 0,
        "badges": calculate_badges([], 0, 0),
    }
    if not user or not user.is_authenticated:
        return empty

    results = list(StageResult.objects.filter(user=user, is_practice=False).values(*RESULT_FIELDS))
    if passed_count is None:
        record = StudentProgress.objects.filter(user=user).values("passed").first()
        passed_count = len(record["passed"] or []) if record else 0
    events, stats = collect_activity([user.pk])
    bonus = events[user.pk]
    xp = total_xp(results) + sum(item["xp"] for item in bonus)
    level = xp // XP_PER_LEVEL + 1
    level_xp = xp % XP_PER_LEVEL
    streak = calculate_streak(results + bonus)
    return {
        "xp": xp,
        "level": level,
        "level_name": level_name(level),
        "level_xp": level_xp,
        "xp_to_next": XP_PER_LEVEL,
        "level_progress": round(level_xp / XP_PER_LEVEL * 100),
        "streak": streak,
        "badges": calculate_badges(results, streak, passed_count, stats[user.pk]),
    }
