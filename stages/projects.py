"""The final project: a student's own program, graded by the teacher and shown in the gallery."""

from datetime import timedelta

from django.db.models import Count, Exists, OuterRef
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from . import telegram
from .analytics import avatar_url_for
from .api import auth_required, json_body, staff_required
from .classroom import parse_grade
from .gamification import XP_PROJECT
from .models import FinalProject, ProjectLike, Stage
from .utils import get_progress, is_unlocked

TITLE_MAX = 100
DESCRIPTION_MAX = 1000
CODE_MAX = 20000
INPUT_MAX = 1000
SENDS_PER_HOUR = 10


def last_stage_order():
    return Stage.objects.filter(is_active=True).order_by("-order").values_list("order", flat=True).first() or 1


def project_unlocked(request):
    total = Stage.objects.filter(is_active=True).count()
    return bool(is_unlocked(get_progress(request, total), last_stage_order()))


def author(user):
    return {
        "id": user.pk,
        "display_name": user.get_full_name() or user.username,
        "username": user.username,
        "avatar_url": avatar_url_for(user),
    }


def serialize_project(item, *, likes=0, liked=False, private=True):
    payload = {
        "id": item.pk,
        "title": item.title,
        "description": item.description,
        "code": item.code,
        "sample_input": item.sample_input,
        "author": author(item.user),
        "likes": likes,
        "liked": liked,
        "graded_at": item.graded_at.isoformat() if item.graded_at else None,
    }
    if private:
        payload.update({
            "status": item.status,
            "status_label": item.get_status_display(),
            "grade": item.grade,
            "teacher_comment": item.teacher_comment,
            "attempts": item.attempts,
            "submitted_at": item.submitted_at.isoformat(),
            "xp": XP_PROJECT.get(item.grade, 0) if item.status == "accepted" else 0,
        })
    return payload


@require_http_methods(["GET", "POST"])
@auth_required
def my_project(request):
    unlocked = project_unlocked(request)
    item = FinalProject.objects.filter(user=request.user).select_related("user__profile").first()
    if request.method == "POST":
        if not unlocked:
            return JsonResponse({"error": "Итоговый проект откроется вместе с последним этапом"}, status=403)
        if item and item.status == "accepted":
            return JsonResponse({"error": "Проект уже принят учителем"}, status=409)
        data = json_body(request) or {}
        title = " ".join(str(data.get("title", "")).split())
        description = str(data.get("description", "")).strip()
        code = str(data.get("code", "")).replace("\r\n", "\n").strip("\n")
        sample_input = str(data.get("sample_input", "")).replace("\r\n", "\n").strip("\n")
        if not title or len(title) > TITLE_MAX:
            return JsonResponse({"error": f"Название — от 1 до {TITLE_MAX} символов"}, status=400)
        if len(description) < 10 or len(description) > DESCRIPTION_MAX:
            return JsonResponse({"error": "Опишите проект: что делает программа (10–1000 символов)"}, status=400)
        if not code.strip():
            return JsonResponse({"error": "Вставьте код проекта"}, status=400)
        if len(code) > CODE_MAX or len(sample_input) > INPUT_MAX:
            return JsonResponse({"error": "Код или пример ввода слишком длинные"}, status=400)
        now = timezone.now()
        if item and item.submitted_at > now - timedelta(hours=1) and item.attempts >= SENDS_PER_HOUR:
            return JsonResponse({"error": "Слишком много отправок, попробуйте через час"}, status=429)
        if item is None:
            item = FinalProject(user=request.user)
        else:
            item.attempts += 1
        item.title, item.description, item.code, item.sample_input = title, description, code, sample_input
        item.status, item.grade, item.submitted_at = "submitted", None, now
        item.save()
        telegram.notify_staff(
            "new_work",
            student=request.user.get_full_name() or request.user.username,
            title=f"Итоговый проект: {title}",
            path="/admin/practice?tab=projects",
        )
    return JsonResponse({
        "unlocked": unlocked,
        "project": serialize_project(item) if item else None,
        "xp": {str(grade): xp for grade, xp in XP_PROJECT.items()},
    })


def gallery_query(user):
    return (
        FinalProject.objects.filter(status="accepted", user__is_active=True)
        .select_related("user__profile")
        .annotate(
            like_count=Count("likes", distinct=True),
            liked=Exists(ProjectLike.objects.filter(project=OuterRef("pk"), user=user)),
        )
    )


@require_http_methods(["GET"])
@auth_required
def gallery(request):
    items = gallery_query(request.user).order_by("-like_count", "-graded_at")[:100]
    return JsonResponse({
        "items": [
            serialize_project(item, likes=item.like_count, liked=item.liked, private=False)
            for item in items
        ],
    })


@require_http_methods(["POST"])
@auth_required
def project_like(request, project_id):
    item = get_object_or_404(FinalProject, pk=project_id, status="accepted")
    if item.user_id == request.user.pk:
        return JsonResponse({"error": "Свой проект лайкнуть нельзя"}, status=400)
    like = ProjectLike.objects.filter(project=item, user=request.user).first()
    if like:
        like.delete()
    else:
        ProjectLike.objects.get_or_create(project=item, user=request.user)
    return JsonResponse({
        "likes": ProjectLike.objects.filter(project=item).count(),
        "liked": like is None,
    })


@require_http_methods(["GET"])
@staff_required
def admin_projects(request):
    status = request.GET.get("status", "submitted")
    items = FinalProject.objects.select_related("user__profile")
    if status in ("submitted", "accepted", "returned"):
        items = items.filter(status=status)
    items = items.order_by("submitted_at" if status == "submitted" else "-submitted_at")[:100]
    counts = {
        key: FinalProject.objects.filter(status=key).count()
        for key in ("submitted", "accepted", "returned")
    }
    return JsonResponse({"items": [serialize_project(item) for item in items], "counts": counts, "status": status})


@require_http_methods(["POST"])
@staff_required
def admin_project_grade(request, project_id):
    item = get_object_or_404(FinalProject.objects.select_related("user"), pk=project_id)
    status, grade, comment, error = parse_grade(json_body(request) or {})
    if error:
        return JsonResponse({"error": error}, status=400)
    item.status, item.grade, item.teacher_comment = status, grade, comment
    item.graded_at = timezone.now()
    item.save(update_fields=["status", "grade", "teacher_comment", "graded_at"])
    telegram.send(
        item.user, f"project_{status}", title=item.title, grade=grade or "", comment=comment,
        path="/gallery" if status == "accepted" else "/project",
    )
    return JsonResponse({"item": serialize_project(item)})
