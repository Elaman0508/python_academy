import json
import random
from pathlib import Path
from datetime import datetime, timedelta
from functools import wraps

from django.conf import settings
from django.db.models import Count
import secrets

from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
import base64
import binascii

from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .analytics import (
    analytics,
    avatar_url_for,
    export_csv,
    format_duration,
    load_students,
    serialize_result,
    serialize_row,
    build_rows,
    topic_stats,
)
from .gamification import leaderboard, summarize_user, xp_for_attempt
from .grading import complete_attempt, grade_attempt
from .i18n import get_stage_lang
from . import telegram
from .models import (
    FEEDBACK_CATEGORIES,
    FEEDBACK_STATUSES,
    Feedback,
    Profile,
    Stage,
    StageQuestion,
    StageResult,
    StudentProgress,
)
from .utils import (
    SESSION_ATTEMPT_KEY,
    get_progress,
    is_unlocked,
    persist_progress,
    pick_questions,
)


def json_body(request):
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def local(obj, field, lang):
    ky = getattr(obj, f"{field}_ky", "")
    return ky if lang == "ky" and ky else getattr(obj, f"{field}_ru", "")


def profile_bio(user):
    try:
        return user.profile.bio
    except Profile.DoesNotExist:
        return ""


NAME_MAX_LENGTH = 60


def clean_names(data):
    """Return (first_name, last_name, error)."""
    first = " ".join(str(data.get("first_name", "")).split())
    last = " ".join(str(data.get("last_name", "")).split())
    if not first:
        return first, last, "Введите имя"
    if len(first) > NAME_MAX_LENGTH or len(last) > NAME_MAX_LENGTH:
        return first, last, f"Имя и фамилия — не длиннее {NAME_MAX_LENGTH} символов"
    return first, last, None


def user_payload(user):
    if not user.is_authenticated:
        return {
            "id": None,
            "username": "",
            "display_name": "Гость",
            "first_name": "",
            "last_name": "",
            "bio": "",
            "avatar_url": None,
            "email": "",
            "is_staff": False,
            "is_authenticated": False,
            "has_password": False,
            "telegram": {"linked": False, "username": "", "notify": False},
        }
    return {
        "id": user.pk,
        "username": user.username,
        "display_name": user.get_full_name() or user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "bio": profile_bio(user),
        "avatar_url": avatar_url_for(user),
        "email": user.email,
        "is_staff": user.is_staff,
        "is_authenticated": True,
        "has_password": user.has_usable_password(),
        "telegram": telegram.telegram_payload(user),
    }


def staff_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            return JsonResponse({"error": "Только для администратора"}, status=403)
        return view(request, *args, **kwargs)
    return wrapped


def auth_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Нужно войти в аккаунт"}, status=401)
        return view(request, *args, **kwargs)
    return wrapped


def serialize_question(item, lang, with_answer=False):
    payload = {
        "id": item["id"],
        "kind": item["kind"],
        "text": item["text_ky"] if lang == "ky" and item["text_ky"] else item["text_ru"],
        "code": item["code"],
        "options": [
            {
                "key": option["key"],
                "label": option["ky"] if lang == "ky" and option["ky"] else option["ru"],
            }
            for option in item["options"]
        ],
    }
    if with_answer:
        payload["correct"] = item["correct"]
        payload["explanation"] = (
            item["explanation_ky"]
            if lang == "ky" and item["explanation_ky"]
            else item["explanation_ru"]
        )
    return payload


def practice_counts(user):
    from .classroom import practice_counts as counts  # classroom imports this module

    return counts(user)


def duels_my_turn(user):
    from .arena import duels_my_turn as count  # arena imports this module

    return count(user)


@require_http_methods(["GET"])
def bootstrap(request):
    get_token(request)
    total = Stage.objects.filter(is_active=True).count()
    return JsonResponse({
        "user": user_payload(request.user),
        "gamification": summarize_user(request.user),
        "lang": get_stage_lang(request),
        "site": {
            "title": "Python Academy",
            "tagline": "13 этапов от первых строк кода до Django",
            "total_stages": total,
        },
        "feedback_new": (
            Feedback.objects.filter(status="new").count() if request.user.is_staff else 0
        ),
        "duels_my_turn": duels_my_turn(request.user),
        "practice": practice_counts(request.user),
        "telegram_bot": settings.TELEGRAM_BOT_USERNAME if telegram.enabled() else "",
    })


@require_http_methods(["POST"])
def auth_login(request):
    data = json_body(request) or {}
    user = authenticate(
        request,
        username=data.get("username", "").strip(),
        password=data.get("password", ""),
    )
    if user is None:
        return JsonResponse({"error": "Неверный логин или пароль"}, status=400)
    login(request, user)
    get_token(request)
    return JsonResponse({"user": user_payload(user)})


@require_http_methods(["POST"])
def auth_register(request):
    data = json_body(request) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    User = get_user_model()
    if not username or not password:
        return JsonResponse({"error": "Введите логин и пароль"}, status=400)
    first_name, last_name, name_error = clean_names(data)
    if name_error:
        return JsonResponse({"error": name_error}, status=400)
    if len(username) > 150:
        return JsonResponse({"error": "Логин слишком длинный (максимум 150 символов)"}, status=400)
    try:
        User.username_validator(username)
    except ValidationError:
        return JsonResponse(
            {"error": "Логин может содержать только буквы, цифры и символы @ . + - _"},
            status=400,
        )
    if User.objects.filter(username__iexact=username).exists():
        return JsonResponse({"error": "Такой логин уже занят"}, status=400)
    try:
        validate_password(password, user=User(username=username))
    except ValidationError as exc:
        return JsonResponse({"error": " ".join(exc.messages)}, status=400)
    user = User.objects.create_user(
        username=username, password=password, first_name=first_name, last_name=last_name
    )
    total = Stage.objects.filter(is_active=True).count()
    # Keep what the visitor already earned as a guest (graded on the server).
    guest_progress = get_progress(request, total)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    persist_progress(user, guest_progress, total)
    get_token(request)
    return JsonResponse({"user": user_payload(user)}, status=201)


@require_http_methods(["POST"])
def auth_logout(request):
    logout(request)
    return JsonResponse({"ok": True})


@require_http_methods(["POST"])
def set_lang(request):
    data = json_body(request) or {}
    lang = data.get("lang")
    if lang not in ("ru", "ky"):
        return JsonResponse({"error": "Unsupported language"}, status=400)
    request.session["lang"] = lang
    request.session.modified = True
    if request.user.is_authenticated:
        # Telegram messages are written in the language the student last picked.
        Profile.objects.update_or_create(user=request.user, defaults={"lang": lang})
    return JsonResponse({"lang": lang})


def stage_summary(stage, progress, results_by_stage, lang):
    passed = stage.order in progress["passed"]
    best = progress["best"].get(str(stage.order))
    attempts = len(results_by_stage.get(stage.pk, []))
    if passed:
        status = "passed"
    elif not is_unlocked(progress, stage.order):
        status = "locked"
    elif attempts:
        status = "in_progress"
    else:
        status = "available"
    return {
        "id": stage.pk,
        "order": stage.order,
        "slug": stage.slug,
        "title": local(stage, "title", lang),
        "title_ru": stage.title_ru,
        "description": local(stage, "description", lang),
        "icon": stage.icon,
        "status": status,
        "locked": not is_unlocked(progress, stage.order),
        "unlocked": is_unlocked(progress, stage.order),
        "passed": passed,
        "best": best,
        "attempts": attempts,
        "questions": stage.questions.filter(is_active=True).count(),
        "pass_percent": stage.pass_percent,
    }


@require_http_methods(["GET"])
def stages(request):
    lang = get_stage_lang(request)
    stages_qs = list(Stage.objects.filter(is_active=True))
    total = len(stages_qs)
    progress = get_progress(request, total)
    results_by_stage = {}
    if request.user.is_authenticated:
        for item in StageResult.objects.filter(user=request.user):
            results_by_stage.setdefault(item.stage_id, []).append(item)
    rows = [stage_summary(stage, progress, results_by_stage, lang) for stage in stages_qs]
    scores = [row["best"] for row in rows if row["best"] is not None]
    return JsonResponse({
        "stages": rows,
        "progress": {
            "percent": round(len(progress["passed"]) / total * 100) if total else 0,
            "passed": len(progress["passed"]),
            "total": total,
            "average": round(sum(scores) / len(scores)) if scores else 0,
            "attempts": sum(len(items) for items in results_by_stage.values()),
            "bank_total": sum(row["questions"] for row in rows),
        },
        "lang": lang,
        "user": user_payload(request.user),
        "gamification": summarize_user(request.user, len(progress["passed"])),
    })


@require_http_methods(["GET"])
def stage_detail(request, slug):
    stage = get_object_or_404(Stage, slug=slug, is_active=True)
    lang = get_stage_lang(request)
    stages_qs = list(Stage.objects.filter(is_active=True))
    progress = get_progress(request, len(stages_qs))
    results = []
    if request.user.is_authenticated:
        results = list(
            StageResult.objects.filter(user=request.user, stage=stage)
            .order_by("-created_at", "-id")
        )
    summary = stage_summary(stage, progress, {stage.pk: results}, lang)
    assignments = [
        {
            "id": item.pk,
            "order": item.order,
            "title": local(item, "title", lang),
            "description": local(item, "description", lang),
            # Hints and answers are for the teacher only: students solve on their own.
            **({
                "hint": local(item, "hint", lang),
                "answer": local(item, "answer", lang),
            } if request.user.is_staff else {}),
        }
        for item in stage.assignments.all()
    ]
    next_stage = next((row for row in stages_qs if row.order == stage.order + 1), None)
    return JsonResponse({
        "stage": {
            **summary,
            "lesson": local(stage, "lesson", lang),
            "code": stage.code,
            "output": stage.output,
            "questions_per_attempt": stage.questions_per_attempt,
        },
        "assignments": assignments,
        "results": [serialize_result(item) for item in results[:10]],
        "next": (
            {"slug": next_stage.slug, "title": local(next_stage, "title", lang)}
            if next_stage else None
        ),
        "lang": lang,
    })


@require_http_methods(["POST"])
def start_test(request, slug):
    stage = get_object_or_404(Stage, slug=slug, is_active=True)
    progress = get_progress(request, Stage.objects.filter(is_active=True).count())
    if not is_unlocked(progress, stage.order):
        return JsonResponse({"error": "Сначала пройдите предыдущий этап"}, status=403)
    questions = pick_questions(request, stage)
    if not questions:
        return JsonResponse({"error": "В этом этапе нет вопросов"}, status=409)
    request.session[SESSION_ATTEMPT_KEY] = {
        "stage_id": stage.pk,
        "slug": stage.slug,
        "mode": "full",
        "started_at": timezone.now().isoformat(),
        "questions": questions,
        "finished": False,
    }
    request.session.modified = True
    lang = get_stage_lang(request)
    return JsonResponse({
        "slug": stage.slug,
        "title": local(stage, "title", lang),
        "pass_percent": stage.pass_percent,
        "questions": [serialize_question(item, lang) for item in questions],
    })


@require_http_methods(["GET"])
def current_attempt(request, slug):
    attempt = request.session.get(SESSION_ATTEMPT_KEY)
    if not attempt or attempt.get("slug") != slug:
        return JsonResponse({"attempt": None})
    stage = get_object_or_404(Stage, slug=slug, is_active=True)
    lang = get_stage_lang(request)
    if attempt.get("finished"):
        result = request.session.get(f"stage_result_{stage.pk}")
        return JsonResponse({"attempt": None, "result": result})
    return JsonResponse({
        "attempt": {
            "slug": slug,
            "title": local(stage, "title", lang),
            "pass_percent": stage.pass_percent,
            "mode": attempt.get("mode", "full"),
            "topic": attempt.get("topic", ""),
            "questions": [serialize_question(item, lang) for item in attempt["questions"]],
        }
    })


@require_http_methods(["POST"])
@auth_required
def retry_test(request, slug):
    stage = get_object_or_404(Stage, slug=slug, is_active=True)
    data = json_body(request) or {}
    topic = str(data.get("topic", "") or stage.title_ru).strip()
    wrong_ids = []
    seen = set()
    results = StageResult.objects.filter(user=request.user, stage=stage).order_by("-created_at")
    for result in results:
        for row in result.details or []:
            if row.get("topic") != topic or row.get("is_correct"):
                continue
            question_id = row.get("question_id")
            if question_id and question_id not in seen:
                seen.add(question_id)
                wrong_ids.append(question_id)
    wrong = list(
        StageQuestion.objects.filter(stage=stage, is_active=True, pk__in=wrong_ids).order_by("order")
    )
    if not wrong:
        return JsonResponse({"error": "По этой теме нет ошибок для повтора"}, status=409)
    count = min(stage.questions_per_attempt, max(5, len(wrong)))
    chosen = wrong[:count]
    if len(chosen) < count:
        excluded = [item.pk for item in chosen]
        extras = list(
            StageQuestion.objects.filter(stage=stage, is_active=True)
            .exclude(pk__in=excluded)
            .order_by("?")[:count - len(chosen)]
        )
        chosen.extend(extras)
    questions = [item.snapshot(shuffle=True) for item in chosen]
    random.SystemRandom().shuffle(questions)
    request.session[SESSION_ATTEMPT_KEY] = {
        "stage_id": stage.pk,
        "slug": stage.slug,
        "mode": "practice",
        "topic": topic,
        "started_at": timezone.now().isoformat(),
        "questions": questions,
        "finished": False,
    }
    request.session.modified = True
    lang = get_stage_lang(request)
    return JsonResponse({
        "slug": stage.slug,
        "title": local(stage, "title", lang),
        "pass_percent": stage.pass_percent,
        "mode": "practice",
        "topic": topic,
        "questions": [serialize_question(item, lang) for item in questions],
    })


@require_http_methods(["POST"])
def submit_test(request, slug):
    attempt = request.session.get(SESSION_ATTEMPT_KEY)
    if not attempt or attempt.get("slug") != slug or attempt.get("finished"):
        return JsonResponse({"error": "Попытка не найдена или уже завершена"}, status=409)
    data = json_body(request) or {}
    answers = data.get("answers", {})
    if not isinstance(answers, dict):
        return JsonResponse({"error": "Неверный формат ответов"}, status=400)
    stage = get_object_or_404(Stage, slug=slug, is_active=True)
    normalized = {}
    for item in attempt["questions"]:
        qid = str(item["id"])
        value = answers.get(qid, [])
        if not isinstance(value, list):
            value = [value]
        normalized[qid] = [str(key) for key in value if key]
    result = grade_attempt(attempt, stage, normalized)
    is_practice = attempt.get("mode") == "practice"
    duration_seconds = None
    started_at = attempt.get("started_at")
    if started_at:
        try:
            duration_seconds = max(
                0, int((timezone.now() - datetime.fromisoformat(started_at)).total_seconds())
            )
        except ValueError:
            duration_seconds = None
    first_clear = (
        not is_practice
        and request.user.is_authenticated
        and result["passed"]
        and not StageResult.objects.filter(user=request.user, stage=stage).exists()
    )
    earned_xp = 0 if is_practice else xp_for_attempt(result, first_clear)
    progress = complete_attempt(request, stage, result, duration_seconds, is_practice)
    lang = get_stage_lang(request)
    details = []
    for row in result["details"]:
        payload = serialize_question(row["item"], lang, with_answer=True)
        payload.update({
            "selected": row["selected"],
            "is_correct": row["is_correct"],
        })
        details.append(payload)
    next_stage = Stage.objects.filter(is_active=True, order=stage.order + 1).first()
    return JsonResponse({
        "result": {
            "score": result["score"],
            "correct": result["correct"],
            "total": result["total"],
            "passed": result["passed"] and not is_practice,
            "is_practice": is_practice,
            "duration_seconds": duration_seconds,
            "duration": format_duration(duration_seconds),
            "details": details,
        },
        "progress": {
            "passed": len(progress["passed"]),
            "total": Stage.objects.filter(is_active=True).count(),
        },
        "earned_xp": earned_xp,
        "gamification": summarize_user(request.user, len(progress["passed"])),
        "next": (
            {"slug": next_stage.slug, "title": local(next_stage, "title", lang)}
            if result["passed"] and not is_practice and next_stage else None
        ),
    })


@require_http_methods(["GET"])
def progress(request):
    stages_qs = list(Stage.objects.filter(is_active=True))
    total = len(stages_qs)
    current = get_progress(request, total)
    lang = get_stage_lang(request)
    results = []
    if request.user.is_authenticated:
        results = list(
            StageResult.objects.filter(user=request.user)
            .select_related("stage")
            .order_by("-created_at", "-id")
        )
    graded_results = [item for item in results if not item.is_practice]
    results_by_stage = {}
    for item in graded_results:
        results_by_stage.setdefault(item.stage_id, []).append(item)
    rows = []
    for stage in stages_qs:
        summary = stage_summary(stage, current, results_by_stage, lang)
        rows.append({
            **summary,
            "last": (
                {
                    "score": results_by_stage[stage.pk][0].score,
                    "created_at": results_by_stage[stage.pk][0].created_at.isoformat(),
                }
                if results_by_stage.get(stage.pk) else None
            ),
        })
    scores = [row["best"] for row in rows if row["best"] is not None]
    return JsonResponse({
        "stages": rows,
        "stats": {
            "percent": round(len(current["passed"]) / total * 100) if total else 0,
            "passed": len(current["passed"]),
            "total": total,
            "average": round(sum(scores) / len(scores)) if scores else 0,
            "attempts": len(graded_results),
            "bank_total": sum(row["questions"] for row in rows),
        },
        "weak_topics": topic_stats(results, 5),
        "recent": [serialize_result(item) for item in results[:10]],
        "user": user_payload(request.user),
        "gamification": summarize_user(request.user, len(current["passed"])),
        "lang": lang,
    })


@require_http_methods(["GET"])
@staff_required
def admin_dashboard(request):
    _, stages, results, all_rows, rows, query, status_filter = load_students(request)
    data = analytics(stages, results, all_rows, timezone.now())
    return JsonResponse({
        "kpis": data["kpis"],
        "activity": data["activity"],
        "scores": data["scores"],
        "stages": [
            {
                "order": item["stage"].order,
                "title": item["stage"].title("ru"),
                "attempts": item["attempts"],
                "pass_rate": item["pass_rate"],
                "average": item["average"],
                "coverage": item["coverage"],
            }
            for item in data["stage_stats"]
        ],
        "top": [serialize_row(row) for row in data["top"]],
        "hard_questions": data["hard_questions"],
        "weak_topics": data["weak_topics"],
        "recent": [serialize_result(item) for item in data["recent"]],
        "students": [serialize_row(row) for row in rows],
        "filters": {"q": query, "status": status_filter},
    })


@require_http_methods(["GET"])
@staff_required
def admin_student(request, user_id):
    user = get_object_or_404(get_user_model(), pk=user_id)
    stages = list(Stage.objects.filter(is_active=True))
    progress = StudentProgress.objects.filter(user=user).first()
    results = list(
        StageResult.objects.filter(user=user)
        .select_related("stage")
        .order_by("-created_at", "-id")
    )
    row = build_rows(
        [user],
        stages,
        {user.pk: progress} if progress else {},
        {user.pk: results},
        timezone.now(),
    )[0]
    passed = set(progress.passed or []) if progress else set()
    best = (progress.best or {}) if progress else {}
    attempts_by_stage = {}
    for item in results:
        if item.is_practice:
            continue
        attempts_by_stage[item.stage_id] = attempts_by_stage.get(item.stage_id, 0) + 1
    stage_rows = [
        {
            "order": stage.order,
            "slug": stage.slug,
            "title": stage.title("ru"),
            "passed": stage.order in passed,
            "best": best.get(str(stage.order)),
            "attempts": attempts_by_stage.get(stage.pk, 0),
        }
        for stage in stages
    ]
    return JsonResponse({
        "student": serialize_row(row),
        "stages": stage_rows,
        "weak_topics": topic_stats(results, 5),
        "results": [serialize_result(item) for item in results],
    })


@require_http_methods(["GET"])
@staff_required
def admin_export(request):
    _, _, _, _, rows, _, _ = load_students(request)
    return export_csv(rows)


FEEDBACK_MAX_LENGTH = 2000
FEEDBACK_HOURLY_LIMIT = 5


def serialize_feedback(item, for_staff=False):
    payload = {
        "id": item.pk,
        "category": item.category,
        "category_label": item.get_category_display(),
        "message": item.message,
        "page": item.page,
        "status": item.status,
        "status_label": item.get_status_display(),
        "reply": item.reply,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }
    if for_staff:
        payload["user"] = (
            {
                "id": item.user.pk,
                "username": item.user.username,
                "display_name": item.user.get_full_name() or item.user.username,
            }
            if item.user else None
        )
        payload["contact"] = item.contact
    return payload


def own_feedback(request):
    if request.user.is_authenticated:
        return Feedback.objects.filter(user=request.user)
    if request.session.session_key:
        return Feedback.objects.filter(user=None, session_key=request.session.session_key)
    return Feedback.objects.none()


@require_http_methods(["GET", "POST"])
def feedback(request):
    if request.method == "GET":
        return JsonResponse({
            "items": [serialize_feedback(item) for item in own_feedback(request)[:50]],
            "categories": [{"value": key, "label": label} for key, label in FEEDBACK_CATEGORIES],
        })
    data = json_body(request) or {}
    message = str(data.get("message", "")).strip()
    category = str(data.get("category", "other"))
    if category not in dict(FEEDBACK_CATEGORIES):
        category = "other"
    if len(message) < 5:
        return JsonResponse({"error": "Опишите проблему или идею подробнее"}, status=400)
    if len(message) > FEEDBACK_MAX_LENGTH:
        return JsonResponse(
            {"error": f"Слишком длинное сообщение (максимум {FEEDBACK_MAX_LENGTH} символов)"},
            status=400,
        )
    if not request.session.session_key:
        request.session.save()
    hour_ago = timezone.now() - timedelta(hours=1)
    if own_feedback(request).filter(created_at__gte=hour_ago).count() >= FEEDBACK_HOURLY_LIMIT:
        return JsonResponse(
            {"error": "Слишком много обращений. Попробуйте через час."}, status=429
        )
    item = Feedback.objects.create(
        user=request.user if request.user.is_authenticated else None,
        session_key="" if request.user.is_authenticated else request.session.session_key,
        contact="" if request.user.is_authenticated else str(data.get("contact", "")).strip()[:150],
        category=category,
        message=message,
        page=str(data.get("page", "")).strip()[:300],
    )
    student = request.user.get_full_name() or request.user.username if request.user.is_authenticated else "гость"
    telegram.notify_staff("new_feedback", student=student, comment=message, path="/admin/feedback", inline_comment=True)
    return JsonResponse({"item": serialize_feedback(item)}, status=201)


@require_http_methods(["GET"])
@staff_required
def admin_feedback(request):
    status_filter = request.GET.get("status", "")
    items = Feedback.objects.select_related("user")
    if status_filter in dict(FEEDBACK_STATUSES):
        items = items.filter(status=status_filter)
    counts = {key: 0 for key, _ in FEEDBACK_STATUSES}
    for row in Feedback.objects.values("status").annotate(n=Count("id")):
        counts[row["status"]] = row["n"]
    return JsonResponse({
        "items": [serialize_feedback(item, for_staff=True) for item in items[:200]],
        "counts": counts,
        "statuses": [{"value": key, "label": label} for key, label in FEEDBACK_STATUSES],
    })


@require_http_methods(["POST"])
@staff_required
def admin_feedback_update(request, feedback_id):
    item = get_object_or_404(Feedback, pk=feedback_id)
    data = json_body(request) or {}
    old_reply = item.reply
    if "reply" in data:
        item.reply = str(data.get("reply") or "").strip()[:FEEDBACK_MAX_LENGTH]
    status = data.get("status")
    if status is not None:
        if status not in dict(FEEDBACK_STATUSES):
            return JsonResponse({"error": "Неизвестный статус"}, status=400)
        item.status = status
    elif item.reply and item.status == "new":
        item.status = "answered"
    item.save()
    if item.user and item.reply and item.reply != old_reply:
        telegram.send(item.user, "feedback_reply", comment=item.reply, path="/support", inline_comment=True)
    return JsonResponse({"item": serialize_feedback(item, for_staff=True)})


@require_http_methods(["GET"])
def leaderboard_view(request):
    period = "week" if request.GET.get("period") == "week" else "all"
    data = leaderboard(period, 50, request.user)
    rows = {id(row): row for row in data["rows"] + ([data["me"]] if data["me"] else [])}
    for row in rows.values():
        row["is_me"] = request.user.is_authenticated and row["user_id"] == request.user.pk
    if not request.user.is_staff:
        # Only staff need user ids (to open a profile); students see names only,
        # and logins that are e-mail addresses lose their domain.
        for row in rows.values():
            row.pop("user_id", None)
            for key in ("username", "display_name"):
                if "@" in row[key]:
                    row[key] = row[key].split("@", 1)[0]
    return JsonResponse({"period": period, **data})


TEMP_PASSWORD_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def temporary_password():
    # Easy to read aloud or dictate: no 0/o, 1/l/i look-alikes.
    chunks = ["".join(secrets.choice(TEMP_PASSWORD_ALPHABET) for _ in range(4)) for _ in range(3)]
    return "-".join(chunks)


@require_http_methods(["POST"])
@staff_required
def admin_reset_password(request, user_id):
    user = get_object_or_404(get_user_model(), pk=user_id)
    if (user.is_staff or user.is_superuser) and not request.user.is_superuser:
        return JsonResponse({"error": "Пароль администратора может сбросить только суперпользователь"}, status=403)
    if user.pk == request.user.pk:
        return JsonResponse({"error": "Свой пароль меняйте на странице «Сменить пароль»"}, status=400)
    password = temporary_password()
    user.set_password(password)
    user.save(update_fields=["password"])
    # set_password() changes the session hash, so the student's open sessions end.
    return JsonResponse({"username": user.username, "password": password})


@require_http_methods(["POST"])
@auth_required
def change_password(request):
    data = json_body(request) or {}
    old_password = str(data.get("old_password", ""))
    new_password = str(data.get("new_password", ""))
    # An account made through Telegram has no password yet: it may set one.
    if request.user.has_usable_password() and not request.user.check_password(old_password):
        return JsonResponse({"error": "Текущий пароль введён неверно"}, status=400)
    try:
        validate_password(new_password, user=request.user)
    except ValidationError as exc:
        return JsonResponse({"error": " ".join(exc.messages)}, status=400)
    request.user.set_password(new_password)
    request.user.save(update_fields=["password"])
    update_session_auth_hash(request, request.user)
    return JsonResponse({"ok": True})


EXAM_TICKETS_FILE = Path(__file__).resolve().parent / "data" / "exam_tickets.json"


@require_http_methods(["GET"])
def exam_tickets(request):
    with EXAM_TICKETS_FILE.open(encoding="utf-8") as handle:
        return JsonResponse(json.load(handle))


AVATAR_MAX_BYTES = 200 * 1024
AVATAR_SIGNATURES = {
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/webp": (b"RIFF",),
}


@require_http_methods(["POST"])
@auth_required
def update_profile(request):
    data = json_body(request) or {}
    first_name, last_name, error = clean_names(data)
    if error:
        return JsonResponse({"error": error}, status=400)
    bio = " ".join(str(data.get("bio", "")).split())[:300]
    user = request.user
    user.first_name, user.last_name = first_name, last_name
    user.save(update_fields=["first_name", "last_name"])
    profile, _ = Profile.objects.get_or_create(user=user)
    profile.bio = bio
    profile.save(update_fields=["bio", "updated_at"])
    return JsonResponse({"user": user_payload(user)})


@require_http_methods(["POST", "DELETE"])
@auth_required
def update_avatar(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == "DELETE":
        profile.avatar, profile.avatar_type, profile.avatar_key = None, "", ""
        profile.save(update_fields=["avatar", "avatar_type", "avatar_key", "updated_at"])
        return JsonResponse({"user": user_payload(request.user)})
    data = json_body(request) or {}
    image = str(data.get("image", ""))
    header, _, encoded = image.partition(",")
    content_type = header.removeprefix("data:").removesuffix(";base64")
    if content_type not in AVATAR_SIGNATURES or not header.endswith(";base64"):
        return JsonResponse({"error": "Загрузите фото в формате JPG, PNG или WebP"}, status=400)
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        return JsonResponse({"error": "Файл повреждён"}, status=400)
    if len(raw) > AVATAR_MAX_BYTES:
        return JsonResponse({"error": "Фото слишком большое"}, status=400)
    if not raw.startswith(AVATAR_SIGNATURES[content_type]) or (
        content_type == "image/webp" and raw[8:12] != b"WEBP"
    ):
        return JsonResponse({"error": "Файл не похож на изображение"}, status=400)
    profile.avatar = raw
    profile.avatar_type = content_type
    profile.avatar_key = secrets.token_hex(16)
    profile.save(update_fields=["avatar", "avatar_type", "avatar_key", "updated_at"])
    return JsonResponse({"user": user_payload(request.user)})


@require_http_methods(["GET"])
def avatar(request, key):
    profile = get_object_or_404(Profile, avatar_key=key)
    if not profile.avatar:
        return HttpResponse(status=404)
    response = HttpResponse(bytes(profile.avatar), content_type=profile.avatar_type)
    # The key changes on every upload, so the image can be cached forever.
    response["Cache-Control"] = "public, max-age=31536000, immutable"
    response["Content-Security-Policy"] = "default-src 'none'"
    return response

