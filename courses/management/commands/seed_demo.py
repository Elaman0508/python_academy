from django.core.management.base import BaseCommand

from courses.management.curriculum_data import LESSONS, TOPICS
from courses.models import (
    Assignment,
    AssignmentCompletion,
    Choice,
    Lesson,
    LessonProgress,
    Question,
    Quiz,
    QuizAttempt,
    Topic,
)


HEAD = {
    "ru": "## Цель урока\nРазберись в теме по шагам и повтори пример самостоятельно.\n\n",
    "ky": "## Сабактын максаты\nТеманы кадамдар менен түшүнүп, мисалды өзүң кайтала.\n\n",
}
STEP = {"ru": "Шаг", "ky": "Кадам"}
CHECK = {
    "ru": (
        "\n\n## Проверь себя\n"
        "- Объясни своими словами главную идею урока.\n"
        "- Повтори шаги без подсказки.\n"
        "- Переходи дальше, когда пример получается самостоятельно."
    ),
    "ky": (
        "\n\n## Өзүңдү текшер\n"
        "- Сабактын негизги идеясын өз сөзүң менен түшүндүр.\n"
        "- Кадамдарды кеңешсиз кайтала.\n"
        "- Мисал өзүң чыкканда кийинкиге өт."
    ),
}


def build_content(points, lang):
    steps = "\n\n".join(
        f"### {STEP[lang]} {number}. {text}" for number, text in enumerate(points, 1)
    )
    return HEAD[lang] + steps + CHECK[lang]


class Command(BaseCommand):
    help = "Создаёт полную программу обучения по списку сабаков (RU/KY)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Удалить прежний контент")

    def handle(self, *args, **options):
        if options["reset"]:
            QuizAttempt.objects.all().delete()
            LessonProgress.objects.all().delete()
            AssignmentCompletion.objects.all().delete()
            Choice.objects.all().delete()
            Question.objects.all().delete()
            Quiz.objects.all().delete()
            Assignment.objects.all().delete()
            Lesson.objects.all().delete()
            Topic.objects.all().delete()
        elif Lesson.objects.exists():
            self.stdout.write("Программа уже есть. Чтобы пересоздать: --reset")
            return

        topics = {}
        for spec in TOPICS:
            topics[spec["order"]] = Topic.objects.create(
                title_ru=spec["title_ru"], title_ky=spec["title_ky"],
                description_ru=spec["description_ru"],
                description_ky=spec["description_ky"],
                icon=spec["icon"], order=spec["order"],
            )

        lessons = {}
        for order, spec in enumerate(LESSONS, 1):
            lesson = Lesson.objects.create(
                topic=topics[spec["topic"]],
                slug=spec["slug"],
                order=order,
                duration=spec["minutes"],
                title_ru=spec["title_ru"], title_ky=spec["title_ky"],
                summary_ru=spec["summary_ru"], summary_ky=spec["summary_ky"],
                content_ru=build_content(spec["points_ru"], "ru"),
                content_ky=build_content(spec["points_ky"], "ky"),
                code=spec["code"], output=spec["output"],
            )
            lessons[spec["slug"]] = lesson

        quiz_slugs = [
            "it-intro", "os-install", "html-basics", "py-lists",
            "py-conditions", "py-loops", "func-def", "oop-class-object",
            "django-http", "django-json",
        ]
        for number, slug in enumerate(quiz_slugs, 1):
            lesson = lessons[slug]
            sibling_titles = [
                item.title_ru for item in Lesson.objects.filter(topic=lesson.topic)
                .exclude(pk=lesson.pk).order_by("order")
            ]
            point_ru = lesson.summary_ru or lesson.title_ru
            point_ky = lesson.summary_ky or lesson.title_ky
            quiz = Quiz.objects.create(
                lesson=lesson, topic=lesson.topic,
                title_ru=f"Тест: {lesson.title_ru}",
                title_ky=f"Тест: {lesson.title_ky}",
                description_ru="Выбери урок, которому соответствует утверждение.",
                description_ky="Туура келген сабакты танда.",
                passing_score=70,
            )
            question = Question.objects.create(
                quiz=quiz, order=1,
                text_ru=f"К какому уроку относится: «{point_ru}»?",
                text_ky=f"Кайсы сабакка туура келет: «{point_ky}»?",
                explanation_ru=f"Это описание урока «{lesson.title_ru}».",
                explanation_ky=f"Бул «{lesson.title_ky}» сабагынын сүрөттөлүшү.",
            )
            options = [lesson.title_ru] + sibling_titles[:3]
            while len(options) < 4:
                options.append(f"Дополнительный урок {len(options)}")
            for index, value in enumerate(options[:4]):
                Choice.objects.create(
                    question=question, order=index + 1,
                    text_ru=value, text_ky=value, is_correct=index == 0,
                )

        assignment_specs = [
            ("it-intro", "Опиши схему работы программы", "Схема работы программы"),
            ("html-tags", "Собери страницу тегов", "Страница с тегами"),
            ("py-str-methods", "Преобразуй строку", "Преобразование строки"),
            ("py-files", "Запиши и прочитай файл", "Файл с заметкой"),
            ("git-github", "Первый коммит", "Первый коммит"),
            ("func-lambda", "Сортировка через lambda", "Сортировка через lambda"),
            ("oop-inheritance", "Два класса с наследованием", "Наследование"),
            ("django-http", "Первый view", "Первый view"),
        ]
        for number, (slug, title_ru, title_ky) in enumerate(assignment_specs, 1):
            lesson = lessons[slug]
            Assignment.objects.create(
                lesson=lesson, topic=lesson.topic, order=number,
                title_ru=title_ru, title_ky=title_ky,
                description_ru=(
                    f"Повтори пример из урока «{lesson.title_ru}», затем измени его "
                    "так, чтобы результат стал твоим собственным."
                ),
                description_ky=(
                    f"«{lesson.title_ky}» сабагындагы мисалды кайтала, андан кийин "
                    "натыйжа өзүңдүк болгудай өзгөрт."
                ),
                hint_ru="Сначала запусти код как есть, потом меняй одно значение.",
                hint_ky="Адегенде кодду өзгөртпөй иштет, андан кийин бир маанини өзгөрт.",
                answer_ru=f"Рабочий пример:\n\n```\n{lesson.code}\n```",
                answer_ky=f"Иштеген мисал:\n\n```\n{lesson.code}\n```",
                difficulty=1 if number < 5 else 2,
            )

        self.stdout.write(self.style.SUCCESS(
            f"Готово: {len(topics)} разделов, {len(lessons)} уроков, "
            f"{len(quiz_slugs)} тестов, {len(assignment_specs)} заданий."
        ))
