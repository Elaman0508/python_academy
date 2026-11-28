from django.test import TestCase

from .models import ExamLevel


class LegacyExamModelTests(TestCase):
    def test_level_string(self):
        level = ExamLevel.objects.create(title_ru="Уровень 1", order=1)
        self.assertIn("Уровень 1", str(level))
