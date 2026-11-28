from django.conf import settings
from django.db import models
from django.utils import timezone

from courses.utils import localized

CHOICES = [("a", "A"), ("b", "B"), ("c", "C"), ("d", "D")]


class ExamLevel(models.Model):
    title_ru = models.CharField("Название (RU)", max_length=160)
    title_ky = models.CharField("Название (KY)", max_length=160, blank=True)
    description_ru = models.TextField("Описание (RU)", blank=True)
    description_ky = models.TextField("Описание (KY)", blank=True)
    unlock_after = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="next_levels", verbose_name="Открывается после",
    )
    pass_percent = models.PositiveIntegerField("Порог сдачи, %", default=80)
    questions_per_attempt = models.PositiveIntegerField("Вопросов в попытке", default=20)
    order = models.PositiveIntegerField("Порядок", default=0)
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Уровень теста"
        verbose_name_plural = "Уровни тестов"

    def __str__(self):
        return self.title_ru

    def title(self, lang="ru"):
        return localized(self, "title", lang)

    def description(self, lang="ru"):
        return localized(self, "description", lang)


class ExamQuestion(models.Model):
    level = models.ForeignKey(
        ExamLevel, on_delete=models.CASCADE, related_name="questions", verbose_name="Уровень"
    )
    text_ru = models.TextField("Вопрос (RU)")
    text_ky = models.TextField("Вопрос (KY)", blank=True)
    option_a_ru = models.CharField("A (RU)", max_length=300)
    option_a_ky = models.CharField("A (KY)", max_length=300, blank=True)
    option_b_ru = models.CharField("B (RU)", max_length=300)
    option_b_ky = models.CharField("B (KY)", max_length=300, blank=True)
    option_c_ru = models.CharField("C (RU)", max_length=300)
    option_c_ky = models.CharField("C (KY)", max_length=300, blank=True)
    option_d_ru = models.CharField("D (RU)", max_length=300)
    option_d_ky = models.CharField("D (KY)", max_length=300, blank=True)
    correct = models.CharField("Правильный ответ", max_length=1, choices=CHOICES, default="a")
    explanation_ru = models.TextField("Пояснение (RU)", blank=True)
    explanation_ky = models.TextField("Пояснение (KY)", blank=True)
    order = models.PositiveIntegerField("Порядок", default=0)
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Вопрос теста"
        verbose_name_plural = "Вопросы тестов"

    def __str__(self):
        return self.text_ru[:70]

    def snapshot(self):
        return {
            "id": self.pk,
            "text_ru": self.text_ru,
            "text_ky": self.text_ky,
            "options": [
                {"key": key, "ru": getattr(self, f"option_{key}_ru"),
                 "ky": getattr(self, f"option_{key}_ky")}
                for key in ("a", "b", "c", "d")
            ],
            "correct": self.correct,
            "explanation_ru": self.explanation_ru,
            "explanation_ky": self.explanation_ky,
        }


class ExamAttempt(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exam_attempts"
    )
    level = models.ForeignKey(
        ExamLevel, on_delete=models.CASCADE, related_name="attempts", verbose_name="Уровень"
    )
    questions = models.JSONField(default=list)
    answers = models.JSONField(default=dict)
    score = models.PositiveIntegerField(default=0)
    correct = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    passed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Попытка теста"
        verbose_name_plural = "Попытки тестов"

    def __str__(self):
        return f"{self.student} — {self.level} — {self.score}%"

    @property
    def is_finished(self):
        return self.finished_at is not None

    def question_ids(self):
        return [item["id"] for item in self.questions]

    def finish(self, answers):
        self.answers = answers
        self.total = len(self.questions)
        self.correct = sum(
            1 for item in self.questions
            if answers.get(str(item["id"])) == item["correct"]
        )
        self.score = round(self.correct / self.total * 100) if self.total else 0
        self.passed = self.score >= self.level.pass_percent
        self.finished_at = timezone.now()
        self.save()
