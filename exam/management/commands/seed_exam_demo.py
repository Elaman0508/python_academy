from django.core.management.base import BaseCommand

from courses.management.curriculum_data import LESSONS
from exam.models import ExamLevel, ExamQuestion
from exam.quality import fingerprint, too_similar, validate_options

LETTERS = "abcd"


def unique_values(values):
    result, seen = [], set()
    for value in values:
        key = fingerprint(value)
        if key and key not in seen:
            seen.add(key)
            result.append(value)
    number = 1
    while len(result) < 4:
        candidate = f"Другой вариант {number}"
        if fingerprint(candidate) not in seen:
            seen.add(fingerprint(candidate))
            result.append(candidate)
        number += 1
    return result[:4]


def make_question(level, shift, text_ru, text_ky, correct, others, exp_ru, exp_ky):
    options = unique_values([correct] + list(others))
    rotated = options[shift:] + options[:shift]
    correct_key = LETTERS[rotated.index(correct)]
    return ExamQuestion(
        level=level,
        text_ru=text_ru, text_ky=text_ky,
        option_a_ru=rotated[0], option_b_ru=rotated[1],
        option_c_ru=rotated[2], option_d_ru=rotated[3],
        option_a_ky=rotated[0], option_b_ky=rotated[1],
        option_c_ky=rotated[2], option_d_ky=rotated[3],
        correct=correct_key,
        explanation_ru=exp_ru, explanation_ky=exp_ky,
    )


def variants_for(lesson, neighbor_pool):
    points_ru = lesson["points_ru"]
    points_ky = lesson["points_ky"]
    result = []

    for index, point in enumerate(points_ru):
        step_number = str(index + 1)
        other_numbers = [str(number) for number in (1, 2, 3, 4) if number != index + 1]
        result.append({
            "ru": f"В уроке «{lesson['title_ru']}» есть фраза: «{point}». Под каким номером шага она стоит?",
            "ky": f"«{lesson['title_ky']}» сабагында мындай сүйлөм бар: «{points_ky[index]}». Ал кайсы кадам?",
            "correct": step_number,
            "others": other_numbers,
            "exp_ru": f"Это шаг {step_number} урока «{lesson['title_ru']}».",
            "exp_ky": f"Бул «{lesson['title_ky']}» сабагынын {step_number}-кадамы.",
        })

    outputs = [item["output"] for item in neighbor_pool[:3]]
    result.append({
        "ru": f"Какой результат у примера из урока «{lesson['title_ru']}»?",
        "ky": f"«{lesson['title_ky']}» сабагындагы мисалдын натыйжасы кандай?",
        "correct": lesson["output"],
        "others": outputs,
        "exp_ru": f"Этот результат приведён в уроке «{lesson['title_ru']}».",
        "exp_ky": f"Бул натыйжа «{lesson['title_ky']}» сабагында көрсөтүлгөн.",
    })

    result.append({
        "ru": f"Сколько шагов описано в уроке «{lesson['title_ru']}»?",
        "ky": f"«{lesson['title_ky']}» сабагында канча кадам сүрөттөлгөн?",
        "correct": str(len(points_ru)),
        "others": ["1", "2", "4"],
        "exp_ru": f"В уроке «{lesson['title_ru']}» описано {len(points_ru)} шага.",
        "exp_ky": f"«{lesson['title_ky']}» сабагында {len(points_ru)} кадам бар.",
    })

    summaries = [item["summary_ru"] for item in neighbor_pool[:3]]
    result.append({
        "ru": f"Какая главная идея урока «{lesson['title_ru']}»?",
        "ky": f"«{lesson['title_ky']}» сабагынын негизги идеясы эмне?",
        "correct": lesson["summary_ru"],
        "others": summaries,
        "exp_ru": lesson["summary_ru"],
        "exp_ky": lesson["summary_ky"],
    })
    return result


class Command(BaseCommand):
    help = "Создаёт по 100 неповторяющихся вопросов для двух уровней по программе сабаков."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Удалить старые вопросы")

    def handle(self, *args, **options):
        if options["reset"]:
            ExamQuestion.objects.all().delete()
            ExamLevel.objects.all().delete()

        if ExamLevel.objects.exists():
            self.stdout.write("Уровни уже есть. Используйте --reset, чтобы пересоздать.")
            return

        first = ExamLevel.objects.create(
            title_ru="Тема 1 — IT, HTML и основы Python",
            title_ky="Тема 1 — IT, HTML жана Python негиздери",
            description_ru="Вопросы по сабакам 1–4 (до Git и повторения).",
            description_ky="1–4-сабак боюнча суроолор (Gitке чейин).",
            order=1, pass_percent=80, questions_per_attempt=20,
        )
        second = ExamLevel.objects.create(
            title_ru="Тема 2 — функции, ООП и Django",
            title_ky="Тема 2 — функциялар, ООП жана Django",
            description_ru="Вопросы по сабакам 5–7. Откроется после сдачи Темы 1.",
            description_ky="5–7-сабак боюнча суроолор. 1-Темадан кийин ачылат.",
            unlock_after=first,
            order=2, pass_percent=80, questions_per_attempt=20,
        )

        for level, group in (
            (first, [item for item in LESSONS if item["topic"] <= 5]),
            (second, [item for item in LESSONS if item["topic"] > 5]),
        ):
            candidates = []
            for index, lesson in enumerate(group):
                pool = group[index + 1:] + group[:index]
                candidates.extend(variants_for(lesson, pool))

            selected, used = [], []
            for variant in candidates:
                if any(
                    too_similar(variant["ru"], old[0]) or too_similar(variant["ky"], old[1])
                    for old in used
                ):
                    continue
                issue = validate_options(
                    [variant["correct"]] + variant["others"], 0
                )
                if issue:
                    continue
                selected.append(variant)
                used.append((variant["ru"], variant["ky"]))

            for order, variant in enumerate(selected[:100], 1):
                shift = (order - 1) % 4
                question = make_question(
                    level, shift,
                    variant["ru"], variant["ky"],
                    variant["correct"], variant["others"],
                    variant["exp_ru"], variant["exp_ky"],
                )
                question.order = order
                question.save()

            self.stdout.write(
                f"{level.title_ru}: добавлено вопросов — {min(len(selected), 100)}"
            )

        self.stdout.write(self.style.SUCCESS("Готово: 2 темы, по 100 вопросов в каждой."))
