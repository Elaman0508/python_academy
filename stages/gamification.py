from datetime import timedelta

from django.utils import timezone

from django.contrib.auth import get_user_model
from django.db.models import Q

from .models import DailyAnswer, Duel, FinalProject, PracticeSubmission, StageResult, StudentProgress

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
# Practice tasks accepted by the teacher, by grade.
XP_PRACTICE = {3: 20, 4: 40, 5: 60}
# The final project accepted by the teacher, by grade.
XP_PROJECT = {3: 100, 4: 150, 5: 200}

# Game-style ranks: every rank has three divisions (III → II → I), one per level.
RANKS = [
    ("bronze", "Бронза"),
    ("silver", "Серебро"),
    ("gold", "Золото"),
    ("platinum", "Платина"),
    ("diamond", "Алмаз"),
    ("master", "Мастер"),
    ("grandmaster", "Грандмастер"),
]
DIVISIONS = ["III", "II", "I"]


def rank_for(level):
    index = (level - 1) // len(DIVISIONS)
    if index >= len(RANKS) - 1:
        code, name = RANKS[-1]
        return {"code": code, "name": name, "division": "", "title": name}
    code, name = RANKS[index]
    division = DIVISIONS[(level - 1) % len(DIVISIONS)]
    return {"code": code, "name": name, "division": division, "title": f"{name} {division}"}


LEVEL_NAMES = [rank_for(1)["title"]]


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
    return rank_for(level)["title"]


def streak_week(items, days=7):
    """Which of the last `days` days (oldest first) had any activity."""
    active = {timezone.localdate(value(item, "created_at")) for item in items}
    today = timezone.localdate()
    return [
        {"date": (today - timedelta(days=offset)).isoformat(), "active": today - timedelta(days=offset) in active}
        for offset in range(days - 1, -1, -1)
    ]


def best_streak(items):
    dates = sorted({timezone.localdate(value(item, "created_at")) for item in items})
    best = run = 0
    previous = None
    for day in dates:
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        best = max(best, run)
        previous = day
    return best


RESULT_FIELDS = ("score", "correct", "passed", "stage_id", "created_at", "duration_seconds")


def collect_activity(user_ids):
    """Bonus XP events (daily question, duels) and counters per user id."""
    events = {uid: [] for uid in user_ids}
    stats = {uid: {"daily_correct": 0, "duels": 0, "duel_wins": 0, "practice": 0} for uid in user_ids}
    # Zero-XP events only keep the day streak going: training tests and sending work.
    for row in StageResult.objects.filter(user_id__in=user_ids, is_practice=True).values("user_id", "created_at"):
        events[row["user_id"]].append({"created_at": row["created_at"], "xp": 0})
    for row in PracticeSubmission.objects.filter(user_id__in=user_ids).values("user_id", "created_at", "submitted_at"):
        for moment in {row["created_at"], row["submitted_at"]}:
            events[row["user_id"]].append({"created_at": moment, "xp": 0})
    for row in FinalProject.objects.filter(user_id__in=user_ids).values(
        "user_id", "status", "grade", "submitted_at", "graded_at"
    ):
        events[row["user_id"]].append({"created_at": row["submitted_at"], "xp": 0})
        if row["status"] == "accepted" and row["graded_at"]:
            events[row["user_id"]].append({"created_at": row["graded_at"], "xp": XP_PROJECT.get(row["grade"], 0)})
    for row in PracticeSubmission.objects.filter(user_id__in=user_ids, status="accepted").values(
        "user_id", "grade", "graded_at"
    ):
        events[row["user_id"]].append({
            "created_at": row["graded_at"],
            "xp": XP_PRACTICE.get(row["grade"], 0),
        })
        stats[row["user_id"]]["practice"] += 1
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


TIER_NAMES = ["", "Бронза", "Серебро", "Золото"]

# Achievement tracks: each has three tiers (bronze, silver, gold) with goals.
ACHIEVEMENTS = [
    ("stages", "Покоритель", "Сдано этапов", (1, 7, 13)),
    ("perfect", "Снайпер", "Этапов сдано на 100%", (1, 5, 13)),
    ("first_try", "Хладнокровие", "Этапов сдано с первой попытки", (1, 5, 10)),
    ("speed", "Скорость", "Этапов сдано быстрее 5 минут", (1, 5, 10)),
    ("streak", "Дисциплина", "Лучшая серия, дней подряд", (3, 7, 30)),
    ("daily", "Эрудит", "Верных ответов на вопрос дня", (5, 20, 50)),
    ("duels", "Дуэлянт", "Сыграно дуэлей", (1, 10, 30)),
    ("wins", "Гладиатор", "Побед в дуэлях", (1, 5, 20)),
    ("grind", "Упорство", "Попыток тестов", (10, 50, 150)),
    ("practice", "Практик", "Практических заданий принято учителем", (1, 15, 40)),
]


def achievement_counts(results, activity, passed_count, stats):
    ordered = sorted(results, key=lambda row: value(row, "created_at"))
    first_attempt = {}
    for item in ordered:
        first_attempt.setdefault(value(item, "stage_id"), item)
    return {
        "stages": passed_count,
        "perfect": len({value(r, "stage_id") for r in results if value(r, "score") == 100}),
        "first_try": sum(1 for item in first_attempt.values() if value(item, "passed")),
        "speed": len({
            value(r, "stage_id") for r in results
            if value(r, "passed") and value(r, "duration_seconds") is not None
            and value(r, "duration_seconds") < 300
        }),
        "streak": best_streak(activity),
        "daily": stats.get("daily_correct", 0),
        "duels": stats.get("duels", 0),
        "wins": stats.get("duel_wins", 0),
        "grind": len(results),
        "practice": stats.get("practice", 0),
    }


def calculate_badges(results, streak, passed_count, stats=None, activity=None):
    counts = achievement_counts(results, activity if activity is not None else results, passed_count, stats or {})
    badges = []
    for code, name, hint, goals in ACHIEVEMENTS:
        count = counts[code]
        tier = sum(1 for goal in goals if count >= goal)
        goal = goals[min(tier, len(goals) - 1)]
        badges.append({
            "code": code,
            "name": name,
            "hint": hint,
            "tier": tier,
            "tier_name": TIER_NAMES[tier],
            "value": count,
            "goal": goal,
            "goals": list(goals),
            "earned": tier > 0,
            "maxed": tier == len(goals),
        })
    return badges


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
        badges = [
            b for b in calculate_badges(results, streak, passed, stats[user_id], results + bonus)
            if b["earned"]
        ]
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
            "rank": rank_for(level),
            "passed": passed,
            "streak": streak,
            "badges": [{"code": b["code"], "name": b["name"], "tier": b["tier"]} for b in badges],
        })
    board.sort(key=lambda row: (-row["xp"], -row["passed"], row["username"]))
    for index, row in enumerate(board, start=1):
        row["place"] = index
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
        "best_streak": 0,
        "active_today": False,
        "week": streak_week([]),
        "rank": rank_for(1),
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
    week = streak_week(results + bonus)
    return {
        "xp": xp,
        "level": level,
        "level_name": level_name(level),
        "level_xp": level_xp,
        "xp_to_next": XP_PER_LEVEL,
        "level_progress": round(level_xp / XP_PER_LEVEL * 100),
        "streak": streak,
        "best_streak": max(streak, best_streak(results + bonus)),
        "active_today": week[-1]["active"],
        "week": week,
        "rank": rank_for(level),
        "next_rank": rank_for(level + 1)["title"],
        "badges": calculate_badges(results, streak, passed_count, stats[user.pk], results + bonus),
    }
