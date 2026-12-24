"""Telegram sign-in (Login Widget) and notifications sent by the bot."""

import hashlib
import hmac
import json
import logging
import time
import urllib.request

from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.http import require_http_methods

from .models import Profile, Stage
from .utils import get_progress, persist_progress

logger = logging.getLogger(__name__)

LOGIN_MAX_AGE = 24 * 60 * 60
SEND_TIMEOUT = 4
LOGIN_FIELDS = ("id", "first_name", "last_name", "username", "photo_url", "auth_date")


def enabled():
    return bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_BOT_USERNAME)


def verify_login(data, now=None):
    """Return the checked widget fields, or None when the data is not from Telegram.

    https://core.telegram.org/widgets/login#checking-authorization
    """
    if not isinstance(data, dict) or not settings.TELEGRAM_BOT_TOKEN:
        return None
    received = str(data.get("hash", ""))
    fields = {key: str(data[key]) for key in LOGIN_FIELDS if data.get(key) not in (None, "")}
    if "id" not in fields or "auth_date" not in fields or not received:
        return None
    check_string = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hashlib.sha256(settings.TELEGRAM_BOT_TOKEN.encode()).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        return None
    try:
        age = (now or time.time()) - int(fields["auth_date"])
        fields["id"] = int(fields["id"])
    except ValueError:
        return None
    if age > LOGIN_MAX_AGE or age < -300:
        return None
    return fields


def telegram_payload(user):
    profile = getattr(user, "profile", None) if user.is_authenticated else None
    linked = bool(profile and profile.telegram_id)
    return {
        "linked": linked,
        "username": profile.telegram_username if linked else "",
        "notify": bool(linked and profile.telegram_notify),
    }


def free_username(tg):
    User = get_user_model()
    base = "".join(ch for ch in tg.get("username", "") if ch.isalnum() or ch in "._-")[:30]
    for candidate in (base, f"tg{tg['id']}"):
        if candidate and not User.objects.filter(username__iexact=candidate).exists():
            return candidate
    return f"tg{tg['id']}_{int(time.time()) % 10000}"


@require_http_methods(["POST"])
def telegram_auth(request):
    """Sign in with Telegram, or link Telegram to the account already signed in."""
    from .api import json_body, user_payload  # api imports gamification, which is fine; avoid a cycle

    if not enabled():
        return JsonResponse({"error": "Вход через Telegram ещё не настроен"}, status=503)
    tg = verify_login(json_body(request) or {})
    if tg is None:
        return JsonResponse({"error": "Telegram не подтвердил вход. Попробуйте ещё раз"}, status=400)
    owner = Profile.objects.filter(telegram_id=tg["id"]).select_related("user").first()
    tg_username = tg.get("username", "")[:64]

    if request.user.is_authenticated:
        if owner and owner.user_id != request.user.pk:
            return JsonResponse({"error": "Этот Telegram уже привязан к другому аккаунту"}, status=409)
        profile, _ = Profile.objects.get_or_create(user=request.user)
        profile.telegram_id = tg["id"]
        profile.telegram_username = tg_username
        profile.telegram_notify = True
        profile.save(update_fields=["telegram_id", "telegram_username", "telegram_notify", "updated_at"])
        send(request.user, "linked")
        return JsonResponse({"user": user_payload(request.user), "created": False})

    created = False
    if owner:
        user = owner.user
        if not user.is_active:
            return JsonResponse({"error": "Аккаунт отключён"}, status=403)
        if owner.telegram_username != tg_username:
            owner.telegram_username = tg_username
            owner.save(update_fields=["telegram_username", "updated_at"])
    else:
        User = get_user_model()
        try:
            with transaction.atomic():
                user = User(
                    username=free_username(tg),
                    first_name=tg.get("first_name", "")[:60] or tg_username or "Ученик",
                    last_name=tg.get("last_name", "")[:60],
                )
                user.set_unusable_password()
                user.save()
                Profile.objects.create(user=user, telegram_id=tg["id"], telegram_username=tg_username)
        except IntegrityError:
            return JsonResponse({"error": "Не удалось создать аккаунт, попробуйте ещё раз"}, status=409)
        created = True
    total = Stage.objects.filter(is_active=True).count()
    guest_progress = get_progress(request, total) if created else None
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    if guest_progress is not None:
        persist_progress(user, guest_progress, total)
    get_token(request)
    return JsonResponse({"user": user_payload(user), "created": created}, status=201 if created else 200)


@require_http_methods(["POST", "DELETE"])
def telegram_settings(request):
    from .api import json_body, user_payload

    if not request.user.is_authenticated:
        return JsonResponse({"error": "Нужно войти в аккаунт"}, status=401)
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == "DELETE":
        if not request.user.has_usable_password():
            return JsonResponse(
                {"error": "Сначала задайте пароль: без Telegram вы не сможете войти"}, status=400
            )
        profile.telegram_id = None
        profile.telegram_username = ""
        profile.save(update_fields=["telegram_id", "telegram_username", "updated_at"])
    else:
        profile.telegram_notify = bool((json_body(request) or {}).get("notify"))
        profile.save(update_fields=["telegram_notify", "updated_at"])
    return JsonResponse({"user": user_payload(request.user)})


# ----------------------------------------------------------------- messages

MESSAGES = {
    "linked": {
        "ru": "✅ Telegram привязан к Python Academy. Сюда придут оценки и ответы учителя.",
        "ky": "✅ Telegram Python Academyге байланды. Бул жерге баалар жана мугалимдин жооптору келет.",
    },
    "accepted": {
        "ru": "✅ Учитель принял задание «{title}». Оценка: {grade}.{comment}\n{link}",
        "ky": "✅ Мугалим «{title}» тапшырмасын кабыл алды. Баа: {grade}.{comment}\n{link}",
    },
    "returned": {
        "ru": "↩️ Задание «{title}» вернули на доработку.{comment}\n{link}",
        "ky": "↩️ «{title}» тапшырмасы оңдоого кайтарылды.{comment}\n{link}",
    },
    "project_accepted": {
        "ru": "🏆 Итоговый проект «{title}» принят! Оценка: {grade}. Он уже в галерее.{comment}\n{link}",
        "ky": "🏆 «{title}» жыйынтык долбоору кабыл алынды! Баа: {grade}. Ал галереяда.{comment}\n{link}",
    },
    "project_returned": {
        "ru": "↩️ Итоговый проект «{title}» вернули на доработку.{comment}\n{link}",
        "ky": "↩️ «{title}» жыйынтык долбоору оңдоого кайтарылды.{comment}\n{link}",
    },
    "feedback_reply": {
        "ru": "💬 Учитель ответил на ваше обращение:\n{comment}\n{link}",
        "ky": "💬 Мугалим кайрылууңузга жооп берди:\n{comment}\n{link}",
    },
    "new_work": {
        "ru": "📥 {student} прислал(а) работу: «{title}».\n{link}",
        "ky": "📥 {student} иш жөнөттү: «{title}».\n{link}",
    },
    "new_feedback": {
        "ru": "🆘 Новое обращение от {student}:\n{comment}\n{link}",
        "ky": "🆘 {student} жаңы кайрылуу жөнөттү:\n{comment}\n{link}",
    },
}
COMMENT_LABEL = {"ru": "\nКомментарий: {0}", "ky": "\nКомментарий: {0}"}


def api_call(method, payload):
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/{method}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=SEND_TIMEOUT) as response:
        return json.load(response)


def send(user, kind, *, title="", grade="", comment="", path="/", student="", inline_comment=False):
    """Message a user through the bot. Never raises: grading must not fail on Telegram."""
    if not enabled():
        return False
    profile = Profile.objects.filter(user=user).first()
    if not profile or not profile.telegram_id or not profile.telegram_notify:
        return False
    lang = profile.lang if profile.lang in ("ru", "ky") else "ru"
    comment = (comment or "").strip()
    if len(comment) > 700:
        comment = comment[:700] + "…"
    if comment and not inline_comment:
        comment_text = COMMENT_LABEL[lang].format(comment)
    else:
        comment_text = comment
    text = MESSAGES[kind][lang].format(
        title=title, grade=grade, comment=comment_text, student=student,
        link=f"{settings.SITE_URL}{path}",
    )
    try:
        api_call("sendMessage", {
            "chat_id": profile.telegram_id,
            "text": text,
            "disable_web_page_preview": True,
        })
        return True
    except Exception as exc:  # network errors, a blocked bot, a wrong token
        logger.warning("Telegram message to user %s failed: %s", user.pk, exc)
        return False


def notify_staff(kind, **kwargs):
    User = get_user_model()
    for teacher in User.objects.filter(is_staff=True, is_active=True, profile__telegram_id__isnull=False):
        send(teacher, kind, **kwargs)
