"""Question of the day and duels between students."""

import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .analytics import avatar_url_for, format_duration
from .api import auth_required, json_body, local, serialize_question
from .gamification import (
    XP_DAILY_CORRECT,
    XP_DAILY_WRONG,
    XP_DUEL_DRAW,
    XP_DUEL_PLAYED,
    XP_DUEL_WIN,
    summarize_user,
)
from .i18n import get_stage_lang
from .models import DailyAnswer, DailyQuestion, Duel, Stage, StageQuestion, StudentProgress

DUEL_QUESTIONS = 10
DUEL_EXPIRE_DAYS = 3
DUELS_PER_DAY = 10
OPEN_DUELS_PER_PAIR = 2


def clean_selected(value):
    if not isinstance(value, list):
        value = [value]
    return sorted({str(key) for key in value if key and str(key) in "abcd"})


# ---------------------------------------------------------------- daily question


def today_question():
    today = timezone.localdate()
    existing = DailyQuestion.objects.filter(date=today).select_related("question__stage").first()
    if existing:
        return existing
    ids = list(
        StageQuestion.objects.filter(is_active=True, stage__is_active=True)
        .order_by("pk").values_list("pk", flat=True)
    )
    if not ids:
        return None
    # Seeded by the date: everyone gets the same question and option order.
    rng = random.Random(today.toordinal())
    question = StageQuestion.objects.select_related("stage").get(pk=rng.choice(ids))
    snapshot = question.snapshot()
    rng.shuffle(snapshot["options"])
    try:
        with transaction.atomic():
            return DailyQuestion.objects.create(date=today, question=question, snapshot=snapshot)
    except IntegrityError:
        return DailyQuestion.objects.select_related("question__stage").get(date=today)


def daily_payload(request, daily, answer):
    lang = get_stage_lang(request)
    total = daily.answers.count()
    correct = daily.answers.filter(is_correct=True).count()
    payload = {
        "date": daily.date.isoformat(),
        "stage": local(daily.question.stage, "title", lang),
        "question": serialize_question(daily.snapshot, lang, with_answer=answer is not None),
        "answer": None,
        "stats": {
            "answers": total,
            "correct_percent": round(correct / total * 100) if total else 0,
        },
        "xp": {"correct": XP_DAILY_CORRECT, "wrong": XP_DAILY_WRONG},
    }
    if answer is not None:
        payload["answer"] = {
            "selected": answer.selected,
            "is_correct": answer.is_correct,
            "xp": XP_DAILY_CORRECT if answer.is_correct else XP_DAILY_WRONG,
        }
    return payload


@require_http_methods(["GET", "POST"])
def daily(request):
    question = today_question()
    if question is None:
        return JsonResponse({"error": "Вопросов пока нет"}, status=404)
    if request.method == "GET":
        answer = None
        if request.user.is_authenticated:
            answer = DailyAnswer.objects.filter(user=request.user, daily=question).first()
        return JsonResponse(daily_payload(request, question, answer))

    if not request.user.is_authenticated:
        return JsonResponse({"error": "Войдите, чтобы ответить и получить XP"}, status=401)
    data = json_body(request) or {}
    selected = clean_selected(data.get("answer", []))
    if not selected:
        return JsonResponse({"error": "Выберите ответ"}, status=400)
    is_correct = selected == sorted(question.snapshot["correct"])
    try:
        with transaction.atomic():
            answer = DailyAnswer.objects.create(
                user=request.user, daily=question, selected=selected, is_correct=is_correct
            )
    except IntegrityError:
        return JsonResponse({"error": "Вы уже ответили на сегодняшний вопрос"}, status=409)
    return JsonResponse({
        **daily_payload(request, question, answer),
        "gamification": summarize_user(request.user),
    })


# ------------------------------------------------------------------------ duels


def expire_old_duels():
    Duel.objects.filter(
        status="pending", created_at__lt=timezone.now() - timedelta(days=DUEL_EXPIRE_DAYS)
    ).update(status="expired")


def public_person(user, viewer):
    name = user.get_full_name() or user.username
    username = user.username
    if not viewer.is_staff:
        # Logins that are e-mail addresses lose their domain, as in the leaderboard.
        username = username.split("@", 1)[0]
        name = name.split("@", 1)[0]
    return {"display_name": name, "username": username, "avatar_url": avatar_url_for(user)}


def highest_unlocked(user, total):
    if user.is_staff:
        return total
    record = StudentProgress.objects.filter(user=user).values("passed").first()
    passed = set(record["passed"] or []) if record else set()
    order = 1
    while order in passed and order < total:
        order += 1
    return order


def side(duel, role):
    return {
        "started": getattr(duel, f"{role}_started_at") is not None,
        "finished": getattr(duel, f"{role}_finished_at") is not None,
        "correct": getattr(duel, f"{role}_correct"),
        "seconds": getattr(duel, f"{role}_seconds"),
        "duration": format_duration(getattr(duel, f"{role}_seconds")),
    }


def duel_payload(duel, viewer, lang, with_review=False):
    role = duel.role_of(viewer)
    other_role = "opponent" if role == "challenger" else "challenger"
    other_user = duel.opponent if role == "challenger" else duel.challenger
    me = side(duel, role)
    them = side(duel, other_role)
    if not me["finished"] and duel.status == "pending":
        # No peeking at the rival's score before playing.
        them["correct"] = None
        them["seconds"] = None
        them["duration"] = None
    outcome = None
    if duel.status == "finished":
        outcome = "draw" if duel.winner_id is None else "win" if duel.winner_id == viewer.pk else "loss"
    xp = 0
    if outcome:
        xp = XP_DUEL_PLAYED + {"win": XP_DUEL_WIN, "draw": XP_DUEL_DRAW, "loss": 0}[outcome]
    payload = {
        "id": duel.pk,
        "role": role,
        "status": duel.status,
        "status_label": duel.get_status_display(),
        "stage": local(duel.stage, "title", lang),
        "total": len(duel.questions),
        "created_at": duel.created_at.isoformat(),
        "expires_at": (duel.created_at + timedelta(days=DUEL_EXPIRE_DAYS)).isoformat(),
        "rival": public_person(other_user, viewer),
        "me": me,
        "them": them,
        "outcome": outcome,
        "xp": xp,
        "can_play": duel.status == "pending" and not me["finished"],
        "can_decline": duel.status == "pending" and role == "opponent" and not me["started"],
    }
    if with_review and me["finished"]:
        answers = getattr(duel, f"{role}_answers") or {}
        review = []
        for item in duel.questions:
            row = serialize_question(item, lang, with_answer=True)
            row["selected"] = answers.get(str(item["id"]), [])
            row["is_correct"] = row["selected"] == sorted(item["correct"])
            review.append(row)
        payload["review"] = review
    return payload


def my_duels(user):
    return Duel.objects.filter(Q(challenger=user) | Q(opponent=user)).select_related(
        "challenger__profile", "opponent__profile", "stage"
    )


def duels_my_turn(user):
    if not user.is_authenticated:
        return 0
    expire_old_duels()
    return Duel.objects.filter(status="pending").filter(
        Q(challenger=user, challenger_finished_at__isnull=True)
        | Q(opponent=user, opponent_finished_at__isnull=True)
    ).count()


@require_http_methods(["GET", "POST"])
@auth_required
def duels(request):
    expire_old_duels()
    lang = get_stage_lang(request)
    if request.method == "GET":
        items = list(my_duels(request.user)[:40])
        return JsonResponse({
            "active": [duel_payload(d, request.user, lang) for d in items if d.status == "pending"],
            "history": [duel_payload(d, request.user, lang) for d in items if d.status != "pending"][:20],
            "wins": Duel.objects.filter(winner=request.user).count(),
            "xp": {"played": XP_DUEL_PLAYED, "win": XP_DUEL_WIN, "draw": XP_DUEL_DRAW},
        })

    data = json_body(request) or {}
    try:
        opponent_id = int(data.get("opponent"))
    except (TypeError, ValueError):
        return JsonResponse({"error": "Выберите соперника"}, status=400)
    if opponent_id == request.user.pk:
        return JsonResponse({"error": "Нельзя вызвать на дуэль самого себя"}, status=400)
    opponent = get_user_model().objects.filter(pk=opponent_id, is_active=True).first()
    if opponent is None:
        return JsonResponse({"error": "Соперник не найден"}, status=404)
    since = timezone.now() - timedelta(days=1)
    if Duel.objects.filter(challenger=request.user, created_at__gte=since).count() >= DUELS_PER_DAY:
        return JsonResponse({"error": f"Не больше {DUELS_PER_DAY} вызовов в день"}, status=429)
    open_pair = Duel.objects.filter(status="pending").filter(
        Q(challenger=request.user, opponent=opponent) | Q(challenger=opponent, opponent=request.user)
    ).count()
    if open_pair >= OPEN_DUELS_PER_PAIR:
        return JsonResponse({"error": "С этим учеником уже есть незаконченные дуэли"}, status=409)

    total = Stage.objects.filter(is_active=True).count()
    limit = min(highest_unlocked(request.user, total), highest_unlocked(opponent, total))
    stages = list(
        Stage.objects.filter(is_active=True, order__lte=limit, questions__is_active=True).distinct()
    )
    if not stages:
        return JsonResponse({"error": "Нет вопросов для дуэли"}, status=409)
    rng = random.SystemRandom()
    stage = rng.choice(stages)
    bank = list(StageQuestion.objects.filter(stage=stage, is_active=True).select_related("stage"))
    chosen = rng.sample(bank, min(DUEL_QUESTIONS, len(bank)))
    duel = Duel.objects.create(
        challenger=request.user,
        opponent=opponent,
        stage=stage,
        questions=[item.snapshot(shuffle=True) for item in chosen],
    )
    return JsonResponse({"duel": duel_payload(duel, request.user, lang)}, status=201)


def get_my_duel(request, duel_id):
    duel = get_object_or_404(my_duels(request.user), pk=duel_id)
    return duel, duel.role_of(request.user)


@require_http_methods(["GET"])
@auth_required
def duel_detail(request, duel_id):
    expire_old_duels()
    duel, _ = get_my_duel(request, duel_id)
    lang = get_stage_lang(request)
    return JsonResponse({"duel": duel_payload(duel, request.user, lang, with_review=True)})


@require_http_methods(["POST"])
@auth_required
def duel_start(request, duel_id):
    expire_old_duels()
    duel, role = get_my_duel(request, duel_id)
    if duel.status != "pending" or getattr(duel, f"{role}_finished_at"):
        return JsonResponse({"error": "Эта дуэль уже сыграна"}, status=409)
    started_field = f"{role}_started_at"
    if getattr(duel, started_field) is None:
        # The clock starts at the first opening; reloading does not reset it.
        setattr(duel, started_field, timezone.now())
        duel.save(update_fields=[started_field])
    lang = get_stage_lang(request)
    return JsonResponse({
        "duel": duel_payload(duel, request.user, lang),
        "started_at": getattr(duel, started_field).isoformat(),
        "questions": [serialize_question(item, lang) for item in duel.questions],
    })


def decide_winner(duel):
    a = (duel.challenger_correct, -duel.challenger_seconds)
    b = (duel.opponent_correct, -duel.opponent_seconds)
    if a > b:
        return duel.challenger_id
    if b > a:
        return duel.opponent_id
    return None


@require_http_methods(["POST"])
@auth_required
def duel_submit(request, duel_id):
    data = json_body(request) or {}
    answers = data.get("answers", {})
    if not isinstance(answers, dict):
        return JsonResponse({"error": "Неверный формат ответов"}, status=400)
    with transaction.atomic():
        duel = get_object_or_404(
            Duel.objects.select_for_update().filter(Q(challenger=request.user) | Q(opponent=request.user)),
            pk=duel_id,
        )
        role = duel.role_of(request.user)
        started = getattr(duel, f"{role}_started_at")
        if duel.status != "pending" or getattr(duel, f"{role}_finished_at") or started is None:
            return JsonResponse({"error": "Дуэль не начата или уже сыграна"}, status=409)
        normalized = {}
        correct = 0
        for item in duel.questions:
            qid = str(item["id"])
            selected = clean_selected(answers.get(qid, []))
            normalized[qid] = selected
            if selected == sorted(item["correct"]):
                correct += 1
        now = timezone.now()
        setattr(duel, f"{role}_answers", normalized)
        setattr(duel, f"{role}_correct", correct)
        setattr(duel, f"{role}_seconds", max(0, int((now - started).total_seconds())))
        setattr(duel, f"{role}_finished_at", now)
        if duel.challenger_finished_at and duel.opponent_finished_at:
            duel.status = "finished"
            duel.finished_at = now
            duel.winner_id = decide_winner(duel)
        duel.save()
    duel = my_duels(request.user).get(pk=duel.pk)
    lang = get_stage_lang(request)
    return JsonResponse({
        "duel": duel_payload(duel, request.user, lang, with_review=True),
        "gamification": summarize_user(request.user),
    })


@require_http_methods(["POST"])
@auth_required
def duel_decline(request, duel_id):
    duel, role = get_my_duel(request, duel_id)
    if duel.status != "pending" or role != "opponent" or duel.opponent_started_at:
        return JsonResponse({"error": "Эту дуэль нельзя отклонить"}, status=409)
    duel.status = "declined"
    duel.finished_at = timezone.now()
    duel.save(update_fields=["status", "finished_at"])
    lang = get_stage_lang(request)
    return JsonResponse({"duel": duel_payload(duel, request.user, lang)})


# ------------------------------------------------------------- public profile


@require_http_methods(["GET"])
def student_profile(request, user_id):
    user = get_object_or_404(
        get_user_model().objects.select_related("profile"), pk=user_id, is_active=True
    )
    lang = get_stage_lang(request)
    record = StudentProgress.objects.filter(user=user).values("passed", "best").first() or {}
    passed = set(record.get("passed") or [])
    best = record.get("best") or {}
    stages = [
        {
            "order": stage.order,
            "title": local(stage, "title", lang),
            "passed": stage.order in passed,
            "best": best.get(str(stage.order)),
        }
        for stage in Stage.objects.filter(is_active=True).order_by("order")
    ]
    finished = list(
        Duel.objects.filter(status="finished")
        .filter(Q(challenger=user) | Q(opponent=user))
        .select_related("challenger__profile", "opponent__profile")
        .order_by("-finished_at")
    )
    wins = sum(1 for duel in finished if duel.winner_id == user.pk)
    draws = sum(1 for duel in finished if duel.winner_id is None)
    recent = []
    for duel in finished[:5]:
        rival = duel.opponent if duel.challenger_id == user.pk else duel.challenger
        mine = duel.challenger_correct if duel.challenger_id == user.pk else duel.opponent_correct
        theirs = duel.opponent_correct if duel.challenger_id == user.pk else duel.challenger_correct
        recent.append({
            "rival": public_person(rival, request.user),
            "outcome": "draw" if duel.winner_id is None else "win" if duel.winner_id == user.pk else "loss",
            "score": f"{mine}:{theirs}",
            "date": duel.finished_at.isoformat(),
        })
    try:
        bio = user.profile.bio
    except Exception:  # no profile row yet
        bio = ""
    return JsonResponse({
        "student": {
            "id": user.pk,
            **public_person(user, request.user),
            "bio": bio,
            "joined": user.date_joined.isoformat(),
            "is_me": request.user.is_authenticated and request.user.pk == user.pk,
            "is_staff": user.is_staff,
        },
        "gamification": summarize_user(user, len(passed)),
        "stages": stages,
        "duels": {
            "played": len(finished),
            "wins": wins,
            "draws": draws,
            "losses": len(finished) - wins - draws,
            "recent": recent,
        },
        "can_challenge": request.user.is_authenticated and request.user.pk != user.pk,
    })
