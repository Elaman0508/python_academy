"""Practice tasks graded by the teacher, announcements and the course certificate."""

import re
from datetime import timedelta

from django.db.models import Min
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .analytics import avatar_url_for
from .api import auth_required, json_body, local, staff_required
from .gamification import XP_PRACTICE, summarize_user
from .i18n import get_stage_lang
from .models import Announcement, PracticeSubmission, Stage, StageAssignment, StageResult, VideoLesson
from .utils import get_progress, is_unlocked

CODE_MAX_LENGTH = 10000
NOTE_MAX_LENGTH = 500
SUBMISSIONS_PER_HOUR = 30
PROJECT_FROM_ORDER = 6  # tasks 6+ of a stage are bigger mini-projects


def serialize_submission(item, with_code=True):
    if item is None:
        return None
    payload = {
        "id": item.pk,
        "status": item.status,
        "status_label": item.get_status_display(),
        "grade": item.grade,
        "teacher_comment": item.teacher_comment,
        "note": item.note,
        "attempts": item.attempts,
        "submitted_at": item.submitted_at.isoformat(),
        "graded_at": item.graded_at.isoformat() if item.graded_at else None,
        "xp": XP_PRACTICE.get(item.grade, 0) if item.status == "accepted" else 0,
    }
    if with_code:
        payload["code"] = item.code
    return payload


def serialize_task(task, lang, submission=None, staff=False):
    payload = {
        "id": task.pk,
        "order": task.order,
        "title": local(task, "title", lang),
        "description": local(task, "description", lang),
        "is_project": task.order >= PROJECT_FROM_ORDER,
        "checks": task.checks or {},
        "submission": serialize_submission(submission),
    }
    if staff:
        payload["hint"] = local(task, "hint", lang)
        payload["answer"] = local(task, "answer", lang)
    return payload


# ------------------------------------------------------------------- students


@require_http_methods(["GET"])
def practice_overview(request):
    lang = get_stage_lang(request)
    stages = list(Stage.objects.filter(is_active=True).order_by("order").prefetch_related("assignments"))
    progress = get_progress(request, len(stages))
    mine = {}
    if request.user.is_authenticated:
        mine = {
            item.assignment_id: item
            for item in PracticeSubmission.objects.filter(user=request.user)
        }
    groups = []
    for stage in stages:
        tasks = [
            serialize_task(task, lang, mine.get(task.pk), request.user.is_staff)
            for task in stage.assignments.all()
        ]
        groups.append({
            "order": stage.order,
            "slug": stage.slug,
            "title": local(stage, "title", lang),
            "unlocked": bool(is_unlocked(progress, stage.order)),
            "tasks": tasks,
        })
    statuses = [item.status for item in mine.values()]
    return JsonResponse({
        "stages": groups,
        "summary": {
            "total": sum(len(group["tasks"]) for group in groups),
            "accepted": statuses.count("accepted"),
            "submitted": statuses.count("submitted"),
            "returned": statuses.count("returned"),
        },
        "xp": {str(grade): xp for grade, xp in XP_PRACTICE.items()},
    })


@require_http_methods(["GET", "POST"])
def practice_task(request, task_id):
    lang = get_stage_lang(request)
    task = get_object_or_404(StageAssignment.objects.select_related("stage"), pk=task_id, stage__is_active=True)
    total = Stage.objects.filter(is_active=True).count()
    unlocked = bool(is_unlocked(get_progress(request, total), task.stage.order))
    submission = None
    if request.user.is_authenticated:
        submission = PracticeSubmission.objects.filter(user=request.user, assignment=task).first()

    if request.method == "POST":
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите, чтобы отправить решение"}, status=401)
        if not unlocked:
            return JsonResponse({"error": "Сначала откройте этот этап"}, status=403)
        if submission and submission.status == "accepted":
            return JsonResponse({"error": "Решение уже принято учителем"}, status=409)
        data = json_body(request) or {}
        code = str(data.get("code", "")).replace("\r\n", "\n").strip("\n")
        note = " ".join(str(data.get("note", "")).split())[:NOTE_MAX_LENGTH]
        if not code.strip():
            return JsonResponse({"error": "Вставьте код решения"}, status=400)
        if len(code) > CODE_MAX_LENGTH:
            return JsonResponse({"error": f"Решение длиннее {CODE_MAX_LENGTH} символов"}, status=400)
        hour_ago = timezone.now() - timedelta(hours=1)
        recent = PracticeSubmission.objects.filter(user=request.user, submitted_at__gte=hour_ago).count()
        if recent >= SUBMISSIONS_PER_HOUR:
            return JsonResponse({"error": "Слишком много отправок, попробуйте через час"}, status=429)
        now = timezone.now()
        if submission is None:
            submission = PracticeSubmission.objects.create(
                user=request.user, assignment=task, code=code, note=note, submitted_at=now
            )
        else:
            submission.code = code
            submission.note = note
            submission.status = "submitted"
            submission.grade = None
            submission.attempts += 1
            submission.submitted_at = now
            submission.save()

    return JsonResponse({
        "task": serialize_task(task, lang, submission, request.user.is_staff),
        "stage": {"order": task.stage.order, "slug": task.stage.slug, "title": local(task.stage, "title", lang)},
        "unlocked": unlocked,
    })


def practice_counts(user):
    if not user.is_authenticated:
        return {"pending": 0, "returned": 0}
    if user.is_staff:
        return {"pending": PracticeSubmission.objects.filter(status="submitted").count(), "returned": 0}
    return {
        "pending": 0,
        "returned": PracticeSubmission.objects.filter(user=user, status="returned").count(),
    }


# -------------------------------------------------------------------- teacher


@require_http_methods(["GET"])
@staff_required
def admin_practice(request):
    lang = get_stage_lang(request)
    status = request.GET.get("status", "submitted")
    items = PracticeSubmission.objects.select_related("user__profile", "assignment__stage")
    if status in ("submitted", "accepted", "returned"):
        items = items.filter(status=status)
    rows = []
    for item in items.order_by("submitted_at" if status == "submitted" else "-submitted_at")[:100]:
        user = item.user
        rows.append({
            **serialize_submission(item),
            "student": {
                "id": user.pk,
                "display_name": user.get_full_name() or user.username,
                "username": user.username,
                "avatar_url": avatar_url_for(user),
            },
            "task": serialize_task(item.assignment, lang, staff=True),
            "stage": {"order": item.assignment.stage.order, "title": local(item.assignment.stage, "title", lang)},
        })
    counts = {
        key: PracticeSubmission.objects.filter(status=key).count()
        for key in ("submitted", "accepted", "returned")
    }
    return JsonResponse({"items": rows, "counts": counts, "status": status})


@require_http_methods(["POST"])
@staff_required
def admin_practice_grade(request, submission_id):
    item = get_object_or_404(PracticeSubmission, pk=submission_id)
    data = json_body(request) or {}
    status = data.get("status")
    if status not in ("accepted", "returned"):
        return JsonResponse({"error": "Выберите: принять или вернуть на доработку"}, status=400)
    comment = str(data.get("teacher_comment", "")).strip()[:2000]
    grade = None
    if status == "accepted":
        try:
            grade = int(data.get("grade"))
        except (TypeError, ValueError):
            grade = None
        if grade not in (3, 4, 5):
            return JsonResponse({"error": "Поставьте оценку 3, 4 или 5"}, status=400)
    elif not comment:
        return JsonResponse({"error": "Напишите, что нужно исправить"}, status=400)
    item.status = status
    item.grade = grade
    item.teacher_comment = comment
    item.graded_at = timezone.now()
    item.save(update_fields=["status", "grade", "teacher_comment", "graded_at"])
    return JsonResponse({"item": serialize_submission(item)})


# --------------------------------------------------------------- announcements


def serialize_announcement(item):
    return {
        "id": item.pk,
        "text": item.text,
        "created_at": item.created_at.isoformat(),
        "author": (item.author.get_full_name() or item.author.username) if item.author else "",
    }


@require_http_methods(["GET", "POST"])
def announcements(request):
    if request.method == "POST":
        if not request.user.is_authenticated or not request.user.is_staff:
            return JsonResponse({"error": "Только для учителя"}, status=403)
        text = str((json_body(request) or {}).get("text", "")).strip()
        if not text:
            return JsonResponse({"error": "Напишите текст объявления"}, status=400)
        if len(text) > 1000:
            return JsonResponse({"error": "Объявление длиннее 1000 символов"}, status=400)
        item = Announcement.objects.create(text=text, author=request.user)
        return JsonResponse({"item": serialize_announcement(item)}, status=201)
    items = Announcement.objects.filter(is_active=True).select_related("author")[:5]
    return JsonResponse({"items": [serialize_announcement(item) for item in items]})


@require_http_methods(["POST"])
@staff_required
def announcement_hide(request, announcement_id):
    item = get_object_or_404(Announcement, pk=announcement_id)
    item.is_active = False
    item.save(update_fields=["is_active"])
    return JsonResponse({"ok": True})


# --------------------------------------------------------------------- videos

YOUTUBE_RE = re.compile(
    r"^(?:https?://)?(?:(?:www\.|m\.)?youtube\.com/"
    r"(?:watch\?(?:[^#]*&)?v=|embed/|shorts/|live/)|youtu\.be/)"
    r"([\w-]{11})(?![\w-])",
    re.ASCII,
)


def serialize_video(item):
    return {"id": item.pk, "title": item.title, "youtube_id": item.youtube_id}


@require_http_methods(["GET", "POST"])
@auth_required
def videos(request):
    """Signed-in students watch; the teacher adds a video by its YouTube link."""
    if request.method == "POST":
        if not request.user.is_staff:
            return JsonResponse({"error": "Только для учителя"}, status=403)
        body = json_body(request) or {}
        title = str(body.get("title", "")).strip()
        match = YOUTUBE_RE.match(str(body.get("url", "")).strip())
        if not title or len(title) > 160:
            return JsonResponse({"error": "Напишите название урока (до 160 символов)"}, status=400)
        if not match:
            return JsonResponse({"error": "Это не похоже на ссылку YouTube"}, status=400)
        if VideoLesson.objects.filter(youtube_id=match[1], is_active=True).exists():
            return JsonResponse({"error": "Это видео уже добавлено"}, status=409)
        item = VideoLesson.objects.create(title=title, youtube_id=match[1])
        return JsonResponse({"item": serialize_video(item)}, status=201)
    items = VideoLesson.objects.filter(is_active=True)
    return JsonResponse({"items": [serialize_video(item) for item in items]})


@require_http_methods(["POST"])
@staff_required
def video_hide(request, video_id):
    item = get_object_or_404(VideoLesson, pk=video_id)
    item.is_active = False
    item.save(update_fields=["is_active"])
    return JsonResponse({"ok": True})


# ----------------------------------------------------------------- certificate


@require_http_methods(["GET"])
@auth_required
def certificate(request):
    stages = list(Stage.objects.filter(is_active=True).order_by("order"))
    progress = get_progress(request, len(stages))
    passed = set(progress["passed"])
    if len(passed) < len(stages):
        return JsonResponse({
            "eligible": False,
            "passed": len(passed),
            "total": len(stages),
        })
    user = request.user
    first_passes = (
        StageResult.objects.filter(user=user, passed=True, is_practice=False)
        .values("stage_id").annotate(first=Min("created_at"))
    )
    completed = max((row["first"] for row in first_passes), default=timezone.now())
    scores = [progress["best"].get(str(stage.order), 0) for stage in stages]
    accepted = PracticeSubmission.objects.filter(user=user, status="accepted").count()
    gamification = summarize_user(user, len(passed))
    return JsonResponse({
        "eligible": True,
        "number": f"PA-{timezone.localtime(completed).year}-{user.pk:04d}",
        "name": user.get_full_name() or user.username,
        "completed_at": completed.isoformat(),
        "stages": len(stages),
        "average": round(sum(scores) / len(scores)) if scores else 0,
        "practice": accepted,
        "rank": gamification["rank"]["title"],
        "xp": gamification["xp"],
    })
