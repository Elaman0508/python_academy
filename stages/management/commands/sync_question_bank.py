from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from stages.models import Stage, StageQuestion

from .import_stage_questions import load_bank, parse_item, question_key

FIELDS = [
    "kind", "code", "correct", "order", "explanation_ru", "explanation_ky", "topic",
    "text_ru", "text_ky",
    "option_a_ru", "option_a_ky", "option_b_ru", "option_b_ky",
    "option_c_ru", "option_c_ky", "option_d_ru", "option_d_ky",
]


class Command(BaseCommand):
    help = (
        "Приводит банк вопросов в базе к JSON-файлам без удаления: вопросы, которых "
        "нет в файле, выключаются (история ответов и вопросы дня сохраняются)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--stage", type=int, help="Только этот этап (по умолчанию все)")
        parser.add_argument("--dry-run", action="store_true", help="Только показать изменения")

    def handle(self, *args, **options):
        stages = Stage.objects.order_by("order")
        if options["stage"]:
            stages = stages.filter(order=options["stage"])
        if not stages.exists():
            raise CommandError("Этапы не найдены. Запусти seed_stages.")
        for stage in stages:
            self.sync(stage, options["dry_run"])

    def sync(self, stage, dry_run):
        wanted = {}
        for index, item in enumerate(load_bank(stage), 1):
            question = parse_item(stage, item, index)
            key = question_key(question.text_ru, question.code)
            if key in wanted:
                raise CommandError(f"Этап {stage.order}, вопрос {index}: дубликат в файле.")
            wanted[key] = question
        existing = {}
        for question in StageQuestion.objects.filter(stage=stage):
            existing.setdefault(question_key(question.text_ru, question.code), question)

        created, updated, disabled = [], [], []
        for key, fresh in wanted.items():
            current = existing.get(key)
            if current is None:
                created.append(fresh)
                continue
            changed = [field for field in FIELDS if getattr(current, field) != getattr(fresh, field)]
            if changed or not current.is_active:
                for field in changed:
                    setattr(current, field, getattr(fresh, field))
                current.is_active = True
                updated.append(current)
        for key, current in existing.items():
            if key not in wanted and current.is_active:
                current.is_active = False
                disabled.append(current)

        if not dry_run:
            with transaction.atomic():
                StageQuestion.objects.bulk_create(created)
                StageQuestion.objects.bulk_update(updated, FIELDS + ["is_active"])
                StageQuestion.objects.bulk_update(disabled, ["is_active"])
        self.stdout.write(
            f"Этап {stage.order}: в файле {len(wanted)}, новых {len(created)}, "
            f"обновлено {len(updated)}, выключено {len(disabled)}"
            + (" (пробный запуск)" if dry_run else "")
        )
