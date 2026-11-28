from django.test import TestCase

from .models import Topic


class LegacyCourseModelTests(TestCase):
    def test_topic_string(self):
        topic = Topic.objects.create(title_ru="Тема", title_ky="Тема", order=1)
        self.assertIn("Тема", str(topic))
