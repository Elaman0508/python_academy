from django.conf import settings
from django.db import models

from .utils import localized


class Topic(models.Model):
    title_ru = models.CharField("Название (RU)", max_length=120)
    title_ky = models.CharField("Название (KY)", max_length=120, blank=True)
    description_ru = models.TextField("Описание (RU)", blank=True)
    description_ky = models.TextField("Описание (KY)", blank=True)
    icon = models.CharField("Иконка", max_length=8, default="◆")
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Раздел"
        verbose_name_plural = "Разделы"

    def __str__(self):
        return self.title_ru

    def title(self, lang="ru"):
        return localized(self, "title", lang)

    def description(self, lang="ru"):
        return localized(self, "description", lang)


class Lesson(models.Model):
    topic = models.ForeignKey(
        Topic, on_delete=models.CASCADE, related_name="lessons", verbose_name="Раздел"
    )
    slug = models.SlugField("Слаг", max_length=120, unique=True)
    title_ru = models.CharField("Название (RU)", max_length=160)
    title_ky = models.CharField("Название (KY)", max_length=160, blank=True)
    summary_ru = models.TextField("Кратко (RU)", blank=True)
    summary_ky = models.TextField("Кратко (KY)", blank=True)
    content_ru = models.TextField("Текст урока (RU)", blank=True)
    content_ky = models.TextField("Текст урока (KY)", blank=True)
    code = models.TextField("Пример кода", blank=True)
    output = models.TextField("Результат выполнения", blank=True)
    duration = models.PositiveIntegerField("Минут", default=10)
    order = models.PositiveIntegerField("Порядок", default=0)
    is_published = models.BooleanField("Опубликован", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Урок"
        verbose_name_plural = "Уроки"

    def __str__(self):
        return self.title_ru

    def title(self, lang="ru"):
        return localized(self, "title", lang)

    def summary(self, lang="ru"):
        return localized(self, "summary", lang)

    def content(self, lang="ru"):
        return localized(self, "content", lang)

    def next_lesson(self):
        return (
            Lesson.objects.filter(is_published=True, order__gt=self.order)
            .order_by("order", "id")
            .first()
        )

    def prev_lesson(self):
        return (
            Lesson.objects.filter(is_published=True, order__lt=self.order)
            .order_by("-order", "-id")
            .first()
        )


class Quiz(models.Model):
    lesson = models.OneToOneField(
        Lesson,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quiz",
        verbose_name="Урок",
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quizzes",
        verbose_name="Раздел",
    )
    title_ru = models.CharField("Название (RU)", max_length=160)
    title_ky = models.CharField("Название (KY)", max_length=160, blank=True)
    description_ru = models.TextField("Описание (RU)", blank=True)
    description_ky = models.TextField("Описание (KY)", blank=True)
    passing_score = models.PositiveIntegerField("Порог сдачи, %", default=60)

    class Meta:
        ordering = ["id"]
        verbose_name = "Тест"
        verbose_name_plural = "Тесты"

    def __str__(self):
        return self.title_ru

    def title(self, lang="ru"):
        return localized(self, "title", lang)

    def description(self, lang="ru"):
        return localized(self, "description", lang)


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text_ru = models.TextField("Вопрос (RU)")
    text_ky = models.TextField("Вопрос (KY)", blank=True)
    explanation_ru = models.TextField("Пояснение (RU)", blank=True)
    explanation_ky = models.TextField("Пояснение (KY)", blank=True)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Вопрос"
        verbose_name_plural = "Вопросы"

    def __str__(self):
        return self.text_ru[:60]

    def text(self, lang="ru"):
        return localized(self, "text", lang)

    def explanation(self, lang="ru"):
        return localized(self, "explanation", lang)

    def correct_choice(self):
        return self.choices.filter(is_correct=True).first()


class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="choices")
    text_ru = models.CharField("Ответ (RU)", max_length=240)
    text_ky = models.CharField("Ответ (KY)", max_length=240, blank=True)
    is_correct = models.BooleanField("Правильный", default=False)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Вариант ответа"
        verbose_name_plural = "Варианты ответа"

    def __str__(self):
        return self.text_ru[:60]

    def text(self, lang="ru"):
        return localized(self, "text", lang)


class Assignment(models.Model):
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assignments",
        verbose_name="Урок",
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assignments",
        verbose_name="Раздел",
    )
    title_ru = models.CharField("Название (RU)", max_length=160)
    title_ky = models.CharField("Название (KY)", max_length=160, blank=True)
    description_ru = models.TextField("Условие (RU)", blank=True)
    description_ky = models.TextField("Условие (KY)", blank=True)
    hint_ru = models.TextField("Подсказка (RU)", blank=True)
    hint_ky = models.TextField("Подсказка (KY)", blank=True)
    answer_ru = models.TextField("Ответ (RU)", blank=True)
    answer_ky = models.TextField("Ответ (KY)", blank=True)
    difficulty = models.PositiveIntegerField("Сложность 1-3", default=1)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Задание"
        verbose_name_plural = "Задания"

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


class BaseProgress(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True
    )
    session_key = models.CharField(max_length=64, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class LessonProgress(BaseProgress):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="progress")
    completed = models.BooleanField("Пройден", default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "lesson"], name="unique_user_lesson_progress"),
            models.UniqueConstraint(
                fields=["session_key", "lesson"], name="unique_session_lesson_progress"
            ),
        ]
        verbose_name = "Прогресс урока"
        verbose_name_plural = "Прогресс уроков"

    def __str__(self):
        return f"{self.lesson} — {'+' if self.completed else '-'}"


class AssignmentCompletion(BaseProgress):
    assignment = models.ForeignKey(
        Assignment, on_delete=models.CASCADE, related_name="completions"
    )
    completed = models.BooleanField("Выполнено", default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "assignment"], name="unique_user_assignment_done"
            ),
            models.UniqueConstraint(
                fields=["session_key", "assignment"], name="unique_session_assignment_done"
            ),
        ]
        verbose_name = "Выполненное задание"
        verbose_name_plural = "Выполненные задания"

    def __str__(self):
        return str(self.assignment)


class QuizAttempt(BaseProgress):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    score = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    correct = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Попытка теста"
        verbose_name_plural = "Попытки тестов"

    @property
    def passed(self):
        return self.score >= self.quiz.passing_score

    def __str__(self):
        return f"{self.quiz} — {self.score}%"
