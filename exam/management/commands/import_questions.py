import json

from django.core.management.base import BaseCommand, CommandError

from exam.models import ExamLevel, ExamQuestion
from exam.quality import fingerprint, too_similar, validate_options


class Command(BaseCommand):
    help = "Импортирует вопросы из JSON-файла: --level 1 --file questions.json"

    def add_arguments(self, parser):
        parser.add_argument("--level", type=int, required=True, help="Номер/ID уровня")
        parser.add_argument("--file", required=True, help="Путь к JSON-файлу")
        parser.add_argument("--reset", action="store_true", help="Удалить старые вопросы уровня")

    def handle(self, *args, **options):
        level = ExamLevel.objects.filter(order=options["level"]).first()
        if level is None:
            level = ExamLevel.objects.filter(pk=options["level"]).first()
        if level is None:
            raise CommandError("Уровень не найден. Сначала запусти seed_exam_demo.")

        try:
            with open(options["file"], encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError) as error:
            raise CommandError(f"Не удалось прочитать файл: {error}")

        if isinstance(data, dict):
            data = data.get("questions", [])
        if not isinstance(data, list):
            raise CommandError("Ожидается список вопросов.")

        if options["reset"]:
            ExamQuestion.objects.filter(level=level).delete()

        existing = list(ExamQuestion.objects.filter(level=level).only("text_ru", "text_ky"))
        known = [(item.text_ru, item.text_ky) for item in existing]
        known_keys = {fingerprint(text) for pair in known for text in pair if text}
        prepared = []

        for index, item in enumerate(data, 1):
            correct = str(item.get("correct", "a")).lower()
            if correct not in "abcd":
                raise CommandError(f"Вопрос {index}: correct должен быть a, b, c или d.")
            values = {
                key: item.get(key, "") or item.get(short, "")
                for key, short in (
                    ("text_ru", "q"), ("text_ky", "q_ky"),
                    ("option_a_ru", "a"), ("option_a_ky", "a_ky"),
                    ("option_b_ru", "b"), ("option_b_ky", "b_ky"),
                    ("option_c_ru", "c"), ("option_c_ky", "c_ky"),
                    ("option_d_ru", "d"), ("option_d_ky", "d_ky"),
                )
            }
            text_ru = values["text_ru"]
            text_ky = values["text_ky"]
            if not text_ru and not text_ky:
                raise CommandError(f"Вопрос {index}: нет текста (поле q/text_ru).")

            for text in (text_ru, text_ky):
                if not text:
                    continue
                key = fingerprint(text)
                if key in known_keys:
                    raise CommandError(
                        f"Вопрос {index}: такой вопрос уже есть в банке вопросов."
                    )
                if any(too_similar(text, old) for pair in known for old in pair if old):
                    raise CommandError(
                        f"Вопрос {index}: слишком похож на уже существующий. "
                        "Измени формулировку."
                    )
                known_keys.add(key)

            option_values = [values[f"option_{letter}_ru"] for letter in "abcd"]
            issue = validate_options(option_values, "abcd".index(correct))
            if issue:
                raise CommandError(f"Вопрос {index}: {issue}.")

            prepared.append(ExamQuestion(
                level=level, correct=correct, order=item.get("order", index),
                explanation_ru=item.get("explain_ru", item.get("explanation_ru", "")),
                explanation_ky=item.get("explain_ky", item.get("explanation_ky", "")),
                **values,
            ))
            known.append((text_ru, text_ky))

        ExamQuestion.objects.bulk_create(prepared)
        self.stdout.write(self.style.SUCCESS(f"Импортировано вопросов: {len(prepared)}"))
