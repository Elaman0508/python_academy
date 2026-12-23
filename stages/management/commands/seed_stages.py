import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from stages.models import Stage, StageAssignment

DATA_FILE = Path(settings.BASE_DIR) / "stages" / "data" / "stages.json"
CHECKS_FILE = DATA_FILE.with_name("checks.json")


class Command(BaseCommand):
    help = "Создаёт 13 этапов из stages/data/stages.json."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Удалить старые этапы и вопросы")

    def handle(self, *args, **options):
        try:
            with DATA_FILE.open(encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError) as error:
            raise CommandError(f"Не удалось прочитать {DATA_FILE}: {error}")

        if options["reset"]:
            removed = StageAssignment.objects.count()
            Stage.objects.all().delete()
            self.stdout.write(f"Удалено этапов со всеми заданиями и вопросами: {removed}")

        checks = json.loads(CHECKS_FILE.read_text(encoding="utf-8")) if CHECKS_FILE.exists() else {}
        created = 0
        for item in data["stages"]:
            assignments = item.pop("assignments", [])
            stage, was_created = Stage.objects.update_or_create(
                order=item["order"],
                defaults={
                    "slug": item["slug"],
                    "title_ru": item["title_ru"],
                    "title_ky": item.get("title_ky", ""),
                    "description_ru": item.get("description_ru", ""),
                    "description_ky": item.get("description_ky", ""),
                    "icon": item.get("icon", "◆"),
                    "lesson_ru": item.get("lesson_ru", ""),
                    "lesson_ky": item.get("lesson_ky", ""),
                    "code": item.get("code", ""),
                    "output": item.get("output", ""),
                    "pass_percent": item.get("pass_percent", 80),
                    "questions_per_attempt": item.get("questions_per_attempt", 20),
                    "is_active": item.get("is_active", True),
                },
            )
            created += int(was_created)
            for assignment in assignments:
                assignment = {**assignment, "checks": checks.get(f"{item['order']}.{assignment['order']}", {})}
                StageAssignment.objects.update_or_create(
                    stage=stage,
                    order=assignment["order"],
                    defaults=assignment,
                )

        self.stdout.write(self.style.SUCCESS(f"Готово: этапов — {len(data['stages'])}, новых — {created}"))
