import random

from django.conf import settings
from django.db import models
from django.utils import timezone

from courses.utils import localized

QUESTION_KINDS = [
    ("single", "Выбор одного ответа"),
    ("multiple", "Выбор нескольких ответов"),
    ("output", "Что выведет код?"),
    ("debug", "Найди ошибку в коде"),
]


class Stage(models.Model):
    slug = models.SlugField("Слаг", max_length=80, unique=True)
    order = models.PositiveIntegerField("Номер этапа", unique=True)
    title_ru = models.CharField("Название (RU)", max_length=160)
    title_ky = models.CharField("Название (KY)", max_length=160, blank=True)
    description_ru = models.TextField("Краткое описание (RU)", blank=True)
    description_ky = models.TextField("Краткое описание (KY)", blank=True)
    icon = models.CharField("Иконка", max_length=8, default="◆")
    lesson_ru = models.TextField("Урок (RU)", blank=True)
    lesson_ky = models.TextField("Урок (KY)", blank=True)
    code = models.TextField("Пример кода", blank=True)
    output = models.TextField("Результат примера", blank=True)
    pass_percent = models.PositiveIntegerField("Порог сдачи, %", default=80)
    questions_per_attempt = models.PositiveIntegerField("Вопросов в попытке", default=20)
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        ordering = ["order"]
        verbose_name = "Этап"
        verbose_name_plural = "Этапы"

    def __str__(self):
        return f"{self.order}. {self.title_ru}"

    def title(self, lang="ru"):
        return localized(self, "title", lang)

    def description(self, lang="ru"):
        return localized(self, "description", lang)

    def lesson(self, lang="ru"):
        return localized(self, "lesson", lang)


class StageAssignment(models.Model):
    stage = models.ForeignKey(
        Stage, on_delete=models.CASCADE, related_name="assignments", verbose_name="Этап"
    )
    title_ru = models.CharField("Название (RU)", max_length=160)
    title_ky = models.CharField("Название (KY)", max_length=160, blank=True)
    description_ru = models.TextField("Условие (RU)", blank=True)
    description_ky = models.TextField("Условие (KY)", blank=True)
    hint_ru = models.TextField("Подсказка (RU)", blank=True)
    hint_ky = models.TextField("Подсказка (KY)", blank=True)
    answer_ru = models.TextField("Ответ (RU)", blank=True)
    answer_ky = models.TextField("Ответ (KY)", blank=True)
    checks = models.JSONField(
        "Автопроверка", default=dict, blank=True,
        help_text="Примеры ввода и вывода, см. frontend/src/autocheck/harness.py",
    )
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Задание этапа"
        verbose_name_plural = "Задания этапов"

    def __str__(self):
        return self.title_ru

    def title(self, lang="ru"):
        return localized(self, "title", lang)

    def description(self, lang="ru"):
        return localized(self, "description", lang)

    def hint(self, lang="ru"):
        return localized(self, "hint", lang)

    def answer(self, lang="ru"):
        return localized(self, "answer", lang)


class StageQuestion(models.Model):
    stage = models.ForeignKey(
        Stage, on_delete=models.CASCADE, related_name="questions", verbose_name="Этап"
    )
    kind = models.CharField("Тип вопроса", max_length=16, choices=QUESTION_KINDS, default="single")
    text_ru = models.TextField("Вопрос (RU)")
    text_ky = models.TextField("Вопрос (KY)", blank=True)
    code = models.TextField("Фрагмент кода", blank=True)
    option_a_ru = models.CharField("A (RU)", max_length=300)
    option_a_ky = models.CharField("A (KY)", max_length=300, blank=True)
    option_b_ru = models.CharField("B (RU)", max_length=300)
    option_b_ky = models.CharField("B (KY)", max_length=300, blank=True)
    option_c_ru = models.CharField("C (RU)", max_length=300)
    option_c_ky = models.CharField("C (KY)", max_length=300, blank=True)
    option_d_ru = models.CharField("D (RU)", max_length=300)
    option_d_ky = models.CharField("D (KY)", max_length=300, blank=True)
    correct = models.CharField("Правильные ответы (abcd)", max_length=4, default="a")
    explanation_ru = models.TextField("Пояснение (RU)", blank=True)
    explanation_ky = models.TextField("Пояснение (KY)", blank=True)
    topic = models.CharField("Тема", max_length=160, blank=True)
    order = models.PositiveIntegerField("Порядок", default=0)
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Вопрос этапа"
        verbose_name_plural = "Вопросы этапов"

    def __str__(self):
        return self.text_ru[:70]

    def text(self, lang="ru"):
        return localized(self, "text", lang)

    def explanation(self, lang="ru"):
        return localized(self, "explanation", lang)

    def correct_keys(self):
        return set(self.correct)

    def snapshot(self, shuffle=False):
        options = [
            {"key": key, "ru": getattr(self, f"option_{key}_ru"),
             "ky": getattr(self, f"option_{key}_ky")}
            for key in "abcd"
        ]
        if shuffle:
            random.SystemRandom().shuffle(options)
        return {
            "id": self.pk,
            "kind": self.kind,
            "text_ru": self.text_ru,
            "text_ky": self.text_ky,
            "code": self.code,
            "options": options,
            "correct": sorted(self.correct_keys()),
            "explanation_ru": self.explanation_ru,
            "explanation_ky": self.explanation_ky,
            "topic": self.topic or self.stage.title_ru,
        }


class StudentProgress(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="stage_progress",
        verbose_name="Ученик",
    )
    passed = models.JSONField("Пройденные этапы", default=list, blank=True)
    best = models.JSONField("Лучшие результаты", default=dict, blank=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        verbose_name = "Прогресс ученика"
        verbose_name_plural = "Прогресс учеников"

    def __str__(self):
        return f"Прогресс: {self.user}"


class StageResult(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="stage_results",
        verbose_name="Ученик",
    )
    stage = models.ForeignKey(
        Stage, on_delete=models.CASCADE, related_name="results", verbose_name="Этап"
    )
    score = models.PositiveIntegerField("Результат, %")
    correct = models.PositiveIntegerField("Правильных ответов", default=0)
    total = models.PositiveIntegerField("Всего вопросов", default=20)
    passed = models.BooleanField("Этап сдан", default=False)
    details = models.JSONField("Детали ответов", default=list, blank=True)
    duration_seconds = models.PositiveIntegerField("Время, сек", null=True, blank=True)
    is_practice = models.BooleanField("Тренировка", default=False)
    created_at = models.DateTimeField("Дата попытки", auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Результат попытки"
        verbose_name_plural = "Результаты попыток"

    def __str__(self):
        return f"{self.user} — {self.stage}: {self.score}%"


FEEDBACK_CATEGORIES = [
    ("bug", "Ошибка на сайте"),
    ("content", "Ошибка в уроке или вопросе"),
    ("idea", "Идея / предложение"),
    ("question", "Вопрос"),
    ("other", "Другое"),
]

FEEDBACK_STATUSES = [
    ("new", "Новое"),
    ("answered", "Отвечено"),
    ("closed", "Закрыто"),
]


class Feedback(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="feedback",
        verbose_name="Ученик",
    )
    session_key = models.CharField("Сессия гостя", max_length=40, blank=True, db_index=True)
    contact = models.CharField("Контакт гостя", max_length=150, blank=True)
    category = models.CharField(
        "Тип", max_length=16, choices=FEEDBACK_CATEGORIES, default="other"
    )
    message = models.TextField("Сообщение")
    page = models.CharField("Страница", max_length=300, blank=True)
    status = models.CharField("Статус", max_length=16, choices=FEEDBACK_STATUSES, default="new")
    reply = models.TextField("Ответ", blank=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Обращение"
        verbose_name_plural = "Обращения"

    def __str__(self):
        return f"{self.get_category_display()}: {self.message[:60]}"


class Profile(models.Model):
    """Extra account data. The photo lives in the database because the
    Vercel filesystem is read-only; images are resized in the browser first."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="Пользователь",
    )
    bio = models.CharField("О себе", max_length=300, blank=True)
    avatar = models.BinaryField("Фото", null=True, blank=True)
    avatar_type = models.CharField("Тип фото", max_length=20, blank=True)
    avatar_key = models.CharField("Ключ фото", max_length=32, blank=True, db_index=True)
    lang = models.CharField("Язык уведомлений", max_length=2, default="ru")
    telegram_id = models.BigIntegerField("Telegram ID", null=True, blank=True, unique=True)
    telegram_username = models.CharField("Telegram", max_length=64, blank=True)
    telegram_notify = models.BooleanField("Уведомления в Telegram", default=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        verbose_name = "Профиль"
        verbose_name_plural = "Профили"

    def __str__(self):
        return f"Профиль: {self.user}"

    @property
    def avatar_url(self):
        return f"/api/avatars/{self.avatar_key}/" if self.avatar_key else None


class DailyQuestion(models.Model):
    """One question per day, the same for every student. The snapshot keeps
    the option order fixed for the whole day."""

    date = models.DateField("Дата", unique=True)
    question = models.ForeignKey(
        StageQuestion, on_delete=models.CASCADE, related_name="daily_uses", verbose_name="Вопрос"
    )
    snapshot = models.JSONField("Снимок вопроса", default=dict)

    class Meta:
        ordering = ["-date"]
        verbose_name = "Вопрос дня"
        verbose_name_plural = "Вопросы дня"

    def __str__(self):
        return f"{self.date}: {self.question}"


class DailyAnswer(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="daily_answers", verbose_name="Ученик",
    )
    daily = models.ForeignKey(
        DailyQuestion, on_delete=models.CASCADE, related_name="answers", verbose_name="Вопрос дня"
    )
    selected = models.JSONField("Ответ", default=list)
    is_correct = models.BooleanField("Верно", default=False)
    created_at = models.DateTimeField("Ответил", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "daily"], name="one_daily_answer_per_user"),
        ]
        verbose_name = "Ответ на вопрос дня"
        verbose_name_plural = "Ответы на вопрос дня"


DUEL_STATUSES = [
    ("pending", "Ждёт соперника"),
    ("finished", "Завершена"),
    ("declined", "Отклонена"),
    ("expired", "Истекла"),
]


class Duel(models.Model):
    """Two students answer the same questions; more correct answers wins,
    a tie is broken by time."""

    challenger = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="duels_sent", verbose_name="Кто вызвал",
    )
    opponent = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="duels_received", verbose_name="Соперник",
    )
    stage = models.ForeignKey(Stage, on_delete=models.CASCADE, related_name="duels", verbose_name="Этап")
    questions = models.JSONField("Вопросы", default=list)
    status = models.CharField("Статус", max_length=20, choices=DUEL_STATUSES, default="pending")
    challenger_started_at = models.DateTimeField(null=True, blank=True)
    challenger_finished_at = models.DateTimeField(null=True, blank=True)
    challenger_correct = models.PositiveSmallIntegerField(null=True, blank=True)
    challenger_seconds = models.PositiveIntegerField(null=True, blank=True)
    challenger_answers = models.JSONField(default=dict, blank=True)
    opponent_started_at = models.DateTimeField(null=True, blank=True)
    opponent_finished_at = models.DateTimeField(null=True, blank=True)
    opponent_correct = models.PositiveSmallIntegerField(null=True, blank=True)
    opponent_seconds = models.PositiveIntegerField(null=True, blank=True)
    opponent_answers = models.JSONField(default=dict, blank=True)
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="duels_won", verbose_name="Победитель",
    )
    created_at = models.DateTimeField("Создана", auto_now_add=True)
    finished_at = models.DateTimeField("Завершена", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Дуэль"
        verbose_name_plural = "Дуэли"

    def __str__(self):
        return f"{self.challenger} vs {self.opponent} ({self.status})"

    def role_of(self, user):
        if user.pk == self.challenger_id:
            return "challenger"
        if user.pk == self.opponent_id:
            return "opponent"
        return None


SUBMISSION_STATUSES = [
    ("submitted", "На проверке"),
    ("accepted", "Принято"),
    ("returned", "На доработку"),
]


class PracticeSubmission(models.Model):
    """A student's solution of a practice task, graded by the teacher."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="practice_submissions", verbose_name="Ученик",
    )
    assignment = models.ForeignKey(
        StageAssignment, on_delete=models.CASCADE, related_name="submissions", verbose_name="Задание"
    )
    code = models.TextField("Решение")
    note = models.CharField("Комментарий ученика", max_length=500, blank=True)
    status = models.CharField("Статус", max_length=20, choices=SUBMISSION_STATUSES, default="submitted")
    grade = models.PositiveSmallIntegerField("Оценка", null=True, blank=True)
    teacher_comment = models.TextField("Комментарий учителя", blank=True)
    attempts = models.PositiveSmallIntegerField("Отправок", default=1)
    created_at = models.DateTimeField("Первая отправка", auto_now_add=True)
    submitted_at = models.DateTimeField("Последняя отправка", default=timezone.now)
    graded_at = models.DateTimeField("Проверено", null=True, blank=True)

    class Meta:
        ordering = ["-submitted_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "assignment"], name="one_submission_per_task"),
        ]
        verbose_name = "Решение задания"
        verbose_name_plural = "Решения заданий"

    def __str__(self):
        return f"{self.user} — {self.assignment} ({self.status})"


class Announcement(models.Model):
    text = models.TextField("Текст")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Автор"
    )
    is_active = models.BooleanField("Показывать", default=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Объявление"
        verbose_name_plural = "Объявления"

    def __str__(self):
        return self.text[:60]


class VideoLesson(models.Model):
    """A YouTube video (public or unlisted) students watch on the site."""

    title = models.CharField("Название", max_length=160)
    youtube_id = models.CharField("ID видео на YouTube", max_length=11)
    is_active = models.BooleanField("Показывать", default=True)
    created_at = models.DateTimeField("Добавлено", auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        verbose_name = "Видеоурок"
        verbose_name_plural = "Видеоуроки"

    def __str__(self):
        return self.title


class PracticeHint(models.Model):
    """A student opened the hint of a task: the best grade for it becomes 4."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="practice_hints", verbose_name="Ученик"
    )
    assignment = models.ForeignKey(
        StageAssignment, on_delete=models.CASCADE, related_name="hints_used", verbose_name="Задание"
    )
    created_at = models.DateTimeField("Открыта", auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "assignment"], name="one_hint_per_task"),
        ]
        verbose_name = "Открытая подсказка"
        verbose_name_plural = "Открытые подсказки"

    def __str__(self):
        return f"{self.user} — {self.assignment}"


class FinalProject(models.Model):
    """The student's own program at the end of the course, shown in the gallery once accepted."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="final_project", verbose_name="Ученик"
    )
    title = models.CharField("Название", max_length=100)
    description = models.TextField("Описание", max_length=1000)
    code = models.TextField("Код")
    sample_input = models.TextField("Пример ввода", blank=True)
    status = models.CharField("Статус", max_length=20, choices=SUBMISSION_STATUSES, default="submitted")
    grade = models.PositiveSmallIntegerField("Оценка", null=True, blank=True)
    teacher_comment = models.TextField("Комментарий учителя", blank=True)
    attempts = models.PositiveSmallIntegerField("Отправок", default=1)
    created_at = models.DateTimeField("Первая отправка", auto_now_add=True)
    submitted_at = models.DateTimeField("Последняя отправка", default=timezone.now)
    graded_at = models.DateTimeField("Проверено", null=True, blank=True)

    class Meta:
        ordering = ["-graded_at", "-submitted_at"]
        verbose_name = "Итоговый проект"
        verbose_name_plural = "Итоговые проекты"

    def __str__(self):
        return f"{self.title} ({self.user})"


class ProjectLike(models.Model):
    project = models.ForeignKey(FinalProject, on_delete=models.CASCADE, related_name="likes", verbose_name="Проект")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="Кто")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "user"], name="one_like_per_project"),
        ]
        verbose_name = "Лайк проекта"
        verbose_name_plural = "Лайки проектов"
