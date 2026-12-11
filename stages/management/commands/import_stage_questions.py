import json
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from stages.models import Stage, StageQuestion

KINDS = {"single", "multiple", "output", "debug"}
CORRECT_RE = re.compile(r"^[abcd]{1,4}$")
WORD_RE = re.compile(r"\w+", re.UNICODE)


def question_key(text, code):
    return " ".join((text + " " + code).split()).lower()


def too_similar(first, second, limit=0.82):
    left = set(WORD_RE.findall(first.lower()))
    right = set(WORD_RE.findall(second.lower()))
    if not left or not right:
        return first.strip().lower() == second.strip().lower()
    return len(left & right) / len(left | right) >= limit


def validate_options(options, correct_index):
    cleaned = [option.strip() for option in options]
    if not all(cleaned):
        return "среди вариантов есть пустой"
    if len(set(cleaned)) != len(cleaned):
        return "варианты ответа повторяются"
    if not 0 <= correct_index < len(options):
        return "неверный номер правильного ответа"
    return None


def parse_item(stage, item, index):
    """Validate one JSON question and return an unsaved StageQuestion."""
    if not isinstance(item, dict):
        raise CommandError(f"Вопрос {index}: ожидается объект JSON.")
    kind = str(item.get("kind", "single")).lower()
    if kind not in KINDS:
        raise CommandError(f"Вопрос {index}: неизвестный тип '{kind}'.")

    correct = str(item.get("correct", "")).lower()
    if not CORRECT_RE.match(correct) or len(set(correct)) != len(correct):
        raise CommandError(f"Вопрос {index}: correct должен содержать a, b, c и/или d без повторов.")
    if kind in ("single", "output", "debug") and len(correct) != 1:
        raise CommandError(f"Вопрос {index}: для типа '{kind}' нужен ровно один правильный ответ.")
    if kind == "multiple" and len(correct) < 2:
        raise CommandError(f"Вопрос {index}: для multiple нужно минимум два правильных ответа.")

    values = {
        key: str(item.get(key, "") or item.get(short, "") or "")
        for key, short in (
            ("text_ru", "q"), ("text_ky", "q_ky"),
            ("option_a_ru", "a"), ("option_a_ky", "a_ky"),
            ("option_b_ru", "b"), ("option_b_ky", "b_ky"),
            ("option_c_ru", "c"), ("option_c_ky", "c_ky"),
            ("option_d_ru", "d"), ("option_d_ky", "d_ky"),
        )
    }
    if not values["text_ru"]:
        raise CommandError(f"Вопрос {index}: нет текста (q/text_ru).")
    code = str(item.get("code", "") or "")
    issue = validate_options(
        [values[f"option_{key}_ru"] for key in "abcd"], "abcd".index(correct[0])
    )
    if issue:
        raise CommandError(f"Вопрос {index}: {issue}.")

    return StageQuestion(
        stage=stage,
        kind=kind,
        code=code,
        correct=correct,
        order=item.get("order", index),
        explanation_ru=str(item.get("explain_ru", item.get("explanation_ru", "")) or ""),
        explanation_ky=str(item.get("explain_ky", item.get("explanation_ky", "")) or ""),
        topic=str(item.get("topic", "") or stage.title_ru),
        **values,
    )


def load_bank(stage, path=None):
    path = Path(path) if path else (
        Path(settings.BASE_DIR) / "stages" / "questions" / f"stage_{stage.order:02d}.json"
    )
    try:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        raise CommandError(f"Не удалось прочитать {path}: {error}")
    if isinstance(data, dict):
        data = data.get("questions", [])
    if not isinstance(data, list) or not data:
        raise CommandError("Ожидается непустой список вопросов.")
    return data


class Command(BaseCommand):
    help = "Импортирует банк вопросов этапа: --stage 1 [--file path.json] [--reset]"

    def add_arguments(self, parser):
        parser.add_argument("--stage", type=int, required=True, help="Номер этапа")
        parser.add_argument("--file", help="Путь к JSON (по умолчанию stages/questions/stage_XX.json)")
        parser.add_argument("--reset", action="store_true", help="Заменить банк вопросов этапа")

    def handle(self, *args, **options):
        stage = Stage.objects.filter(order=options["stage"]).first()
        if stage is None:
            raise CommandError(f"Этап {options['stage']} не найден. Запусти seed_stages.")

        data = load_bank(stage, options["file"])

        prepared = []
        known = []
        if not options["reset"]:
            known = [
                (question_key(item.text_ru, item.code), item.text_ru, item.text_ky)
                for item in StageQuestion.objects.filter(stage=stage).only("text_ru", "text_ky", "code")
            ]
        for index, item in enumerate(data, 1):
            question = parse_item(stage, item, index)
            values = {"text_ru": question.text_ru, "text_ky": question.text_ky}
            code = question.code
            key = question_key(values["text_ru"], code)
            for old_key, old_ru, old_ky in known:
                if key == old_key:
                    raise CommandError(f"Вопрос {index}: такой вопрос уже есть в банке.")
                if not code and too_similar(values["text_ru"], old_ru):
                    raise CommandError(f"Вопрос {index}: слишком похож на существующий: {old_ru[:60]}")

            prepared.append(question)
            known.append((key, values["text_ru"], values["text_ky"]))

        with transaction.atomic():
            if options["reset"]:
                StageQuestion.objects.filter(stage=stage).delete()
            StageQuestion.objects.bulk_create(prepared)

        self.stdout.write(self.style.SUCCESS(
            f"Этап {stage.order}: импортировано вопросов — {len(prepared)}"
        ))
        if len(prepared) < stage.questions_per_attempt * 3:
            self.stdout.write("Внимание: вопросов меньше, чем на 3 разные попытки.")
