import json

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .gamification import XP_DAILY_CORRECT, XP_DUEL_PLAYED, XP_DUEL_WIN
from .models import Announcement, DailyQuestion, PracticeSubmission, Duel, Feedback, Stage, StageAssignment, StageQuestion, StageResult, StudentProgress
from .utils import SESSION_ATTEMPT_KEY, SESSION_PROGRESS_KEY, sanitize_progress


class StageSiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_stages", "--reset", verbosity=0)
        call_command("import_stage_questions", "--stage", "1", "--reset", verbosity=0)
        call_command("import_stage_questions", "--stage", "2", "--reset", verbosity=0)

    def test_stages_are_seeded(self):
        self.assertEqual(Stage.objects.filter(is_active=True).count(), 13)
        self.assertEqual(StageQuestion.objects.filter(stage__order=1).count(), 64)
        self.assertEqual(StageQuestion.objects.filter(stage__order=2).count(), 62)
        self.assertEqual(StageAssignment.objects.filter(stage__order=1).count(), 7)
        self.assertEqual(StageAssignment.objects.filter(stage__order=2).count(), 7)

    def test_spa_shell_is_served_without_django_templates(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<div id="root"></div>')
        self.assertContains(response, "/assets/")
        self.assertNotContains(response, "data-stage=")

    def test_stages_api_returns_all_stages(self):
        response = self.client.get(reverse("api_stages"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["stages"]), 13)
        self.assertEqual(data["stages"][0]["status"], "available")
        self.assertEqual(data["progress"]["total"], 13)
        self.assertEqual(data["progress"]["bank_total"], 126)

    def test_second_stage_is_locked_until_first_is_passed(self):
        second = Stage.objects.get(order=2)
        detail = self.client.get(reverse("api_stage_detail", args=[second.slug]))
        self.assertTrue(detail.json()["stage"]["locked"])
        start = self.client.post(reverse("api_stage_start", args=[second.slug]))
        self.assertEqual(start.status_code, 403)
        self.assertNotIn(SESSION_ATTEMPT_KEY, self.client.session)

    def test_staff_can_open_any_stage(self):
        get_user_model().objects.create_user(username="teacher-open", password="strong-pass-123", is_staff=True)
        self.client.login(username="teacher-open", password="strong-pass-123")
        second = Stage.objects.get(order=2)
        detail = self.client.get(reverse("api_stage_detail", args=[second.slug]))
        self.assertFalse(detail.json()["stage"]["locked"])
        start = self.client.post(reverse("api_stage_start", args=[second.slug]))
        self.assertEqual(start.status_code, 200)

    def test_test_has_twenty_unique_questions(self):
        first = Stage.objects.get(order=1)
        response = self.client.post(reverse("api_stage_start", args=[first.slug]))
        self.assertEqual(response.status_code, 200)
        questions = response.json()["questions"]
        self.assertEqual(len(questions), 20)
        self.assertEqual(len({item["id"] for item in questions}), 20)
        self.assertTrue(all(len(item["options"]) == 4 for item in questions))
        self.assertTrue(all("correct" not in item for item in questions))

    def test_current_attempt_returns_started_test(self):
        first = Stage.objects.get(order=1)
        started = self.client.post(reverse("api_stage_start", args=[first.slug]))
        response = self.client.get(reverse("api_stage_attempt", args=[first.slug]))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["attempt"]["mode"], "full")
        self.assertEqual(len(data["attempt"]["questions"]), len(started.json()["questions"]))

        self.answer(16)
        finished = self.client.get(reverse("api_stage_attempt", args=[first.slug]))
        self.assertEqual(finished.status_code, 200)
        self.assertIsNone(finished.json()["attempt"])
        self.assertIn("result", finished.json())

    def test_threshold_80_percent(self):
        first = Stage.objects.get(order=1)
        self.client.post(reverse("api_stage_start", args=[first.slug]))
        self.assertTrue(self.answer(16))
        session = self.client.session
        self.assertEqual(session[SESSION_PROGRESS_KEY]["best"]["1"], 80)
        self.assertEqual(session[SESSION_PROGRESS_KEY]["passed"], [1])
        second = Stage.objects.get(order=2)
        detail = self.client.get(reverse("api_stage_detail", args=[second.slug]))
        self.assertFalse(detail.json()["stage"]["locked"])

    def test_fifteen_correct_answers_do_not_unlock_next_stage(self):
        first = Stage.objects.get(order=1)
        self.client.post(reverse("api_stage_start", args=[first.slug]))
        self.assertFalse(self.answer(15))
        self.assertEqual(self.client.session[SESSION_PROGRESS_KEY]["passed"], [])
        second = Stage.objects.get(order=2)
        detail = self.client.get(reverse("api_stage_detail", args=[second.slug]))
        self.assertTrue(detail.json()["stage"]["locked"])

    def test_second_attempt_uses_other_questions(self):
        first = Stage.objects.get(order=1)
        self.client.post(reverse("api_stage_start", args=[first.slug]))
        seen = {item["id"] for item in self.client.session[SESSION_ATTEMPT_KEY]["questions"]}
        self.answer(20)
        self.client.post(reverse("api_stage_start", args=[first.slug]))
        again = {item["id"] for item in self.client.session[SESSION_ATTEMPT_KEY]["questions"]}
        self.assertFalse(seen & again)

    def test_sanitize_progress_drops_invalid_values(self):
        self.assertEqual(
            sanitize_progress({"passed": [1, 99, "2"], "best": {"1": 95, "5": 500}}, 13),
            {"passed": [1, 2], "best": {"1": 95}},
        )

    def test_authenticated_progress_and_result_are_saved(self):
        user = get_user_model().objects.create_user(username="pupil", password="strong-pass-123")
        self.client.force_login(user)
        self.client.post(reverse("api_stage_start", args=[self._slug()]))
        submitted = self.submit_answer(16)
        self.assertTrue(submitted["result"]["passed"])
        self.assertIsNotNone(submitted["result"]["duration_seconds"])
        record = StudentProgress.objects.get(user=user)
        self.assertEqual(record.passed, [1])
        self.assertEqual(record.best["1"], 80)
        results = StageResult.objects.filter(user=user, stage__order=1)
        self.assertEqual(results.count(), 1)
        self.assertEqual(len(results.first().details), 20)
        self.assertEqual(results.first().duration_seconds, submitted["result"]["duration_seconds"])
        self.assertTrue(all(row["topic"] for row in results.first().details))
        response = self.client.get(reverse("api_progress"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["stats"]["passed"], 1)
        self.assertEqual(data["stats"]["attempts"], 1)
        self.assertEqual(data["weak_topics"][0]["attempts"], 20)
        gamification = data["gamification"]
        self.assertEqual(gamification["xp"], 490)
        self.assertEqual(gamification["streak"], 1)
        badges = {badge["code"]: badge for badge in gamification["badges"]}
        self.assertEqual(badges["stages"]["tier"], 1)
        self.assertEqual(badges["stages"]["tier_name"], "Бронза")
        self.assertEqual(badges["first_try"]["value"], 1)
        self.assertEqual(badges["grind"]["tier"], 0)
        self.assertEqual(gamification["rank"]["title"], "Бронза III")

    def test_practice_retry_does_not_change_progress_or_xp(self):
        user = get_user_model().objects.create_user(username="trainer", password="strong-pass-123")
        self.client.force_login(user)
        stage = Stage.objects.get(order=1)
        self.client.post(reverse("api_stage_start", args=[stage.slug]))
        self.assertFalse(self.answer(5))

        response = self.client.post(
            reverse("api_stage_retry", args=[stage.slug]),
            data=json.dumps({"topic": stage.title_ru}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["mode"], "practice")
        self.assertGreaterEqual(len(response.json()["questions"]), 5)

        submitted = self.submit_answer(20)
        self.assertFalse(submitted["result"]["passed"])
        self.assertTrue(submitted["result"]["is_practice"])
        self.assertEqual(submitted["earned_xp"], 0)
        self.assertEqual(StageResult.objects.filter(user=user).count(), 2)
        self.assertTrue(StageResult.objects.filter(user=user, is_practice=True).exists())
        progress = self.client.get(reverse("api_progress")).json()
        self.assertEqual(progress["stats"]["attempts"], 1)
        self.assertEqual(progress["stats"]["passed"], 0)
        self.assertEqual(progress["gamification"]["xp"], 75)

    def test_start_ignores_inactive_questions(self):
        stage = Stage.objects.get(order=1)
        active_ids = list(
            StageQuestion.objects.filter(stage=stage).order_by("id").values_list("id", flat=True)[:10]
        )
        StageQuestion.objects.filter(stage=stage).exclude(pk__in=active_ids).update(is_active=False)
        response = self.client.post(reverse("api_stage_start", args=[stage.slug]))
        self.assertEqual(response.status_code, 200)
        ids = {item["id"] for item in response.json()["questions"]}
        self.assertEqual(ids, set(active_ids))

    def test_client_cannot_forge_progress(self):
        user = get_user_model().objects.create_user(username="forger", password="strong-pass-123")
        self.client.force_login(user)
        response = self.client.post(
            "/api/progress/sync/",
            data='{"passed": [1, 2, 3], "best": {"1": 100}}',
            content_type="application/json",
        )
        self.assertNotEqual(response.status_code, 200)
        self.assertFalse(StudentProgress.objects.filter(user=user).exists())
        second = Stage.objects.get(order=2)
        detail = self.client.get(reverse("api_stage_detail", args=[second.slug]))
        self.assertTrue(detail.json()["stage"]["locked"])

    def register(self, username, password, first_name="Айбек", last_name="Асанов"):
        return self.client.post(
            reverse("api_register"),
            data=json.dumps({
                "username": username, "password": password,
                "first_name": first_name, "last_name": last_name,
            }),
            content_type="application/json",
        )

    def test_register_requires_first_name_and_shows_full_name(self):
        self.assertEqual(self.register("noname", "strong-pass-123", first_name="  ").status_code, 400)
        response = self.register("named", "strong-pass-123", "  Айбек ", "Асанов")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["display_name"], "Айбек Асанов")

    def test_profile_update_and_avatar(self):
        import base64
        user = get_user_model().objects.create_user(username="photo", password="strong-pass-123")
        self.assertEqual(self.client.post(reverse("api_profile"), "{}", content_type="application/json").status_code, 401)
        self.client.force_login(user)
        saved = self.client.post(
            reverse("api_profile"),
            data=json.dumps({"first_name": "Нурлан", "last_name": "", "bio": "Люблю Python"}),
            content_type="application/json",
        ).json()["user"]
        self.assertEqual(saved["display_name"], "Нурлан")
        self.assertEqual(saved["bio"], "Люблю Python")

        url = reverse("api_profile_avatar")
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
        def upload(content_type, raw):
            image = f"data:{content_type};base64," + base64.b64encode(raw).decode()
            return self.client.post(url, data=json.dumps({"image": image}), content_type="application/json")
        self.assertEqual(upload("image/svg+xml", b"<svg/>").status_code, 400)
        self.assertEqual(upload("image/png", b"<html>not a png</html>").status_code, 400)
        self.assertEqual(upload("image/png", png + b"0" * 210_000).status_code, 400)
        ok = upload("image/png", png)
        self.assertEqual(ok.status_code, 200)
        avatar_url = ok.json()["user"]["avatar_url"]
        served = self.client_class().get(avatar_url)
        self.assertEqual(served.status_code, 200)
        self.assertEqual(served["Content-Type"], "image/png")
        self.assertEqual(served.content, png)
        self.assertIn("immutable", served["Cache-Control"])

        StageResult.objects.create(user=user, stage=Stage.objects.get(order=1), score=50, correct=10, total=20)
        row = self.client.get(reverse("api_leaderboard")).json()["rows"][0]
        self.assertEqual(row["avatar_url"], avatar_url)
        self.assertEqual(row["display_name"], "Нурлан")

        removed = self.client.delete(url).json()["user"]
        self.assertIsNone(removed["avatar_url"])
        self.assertEqual(self.client.get(avatar_url).status_code, 404)

    def test_register_creates_student_and_logs_in(self):
        response = self.register("new-student", "strong-pass-123")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["username"], "new-student")
        user = get_user_model().objects.get(username="new-student")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password("strong-pass-123"))
        boot = self.client.get(reverse("api_bootstrap")).json()
        self.assertTrue(boot["user"]["is_authenticated"])
        self.assertEqual(self.client.get(reverse("api_admin_analytics")).status_code, 403)

    def test_register_rejects_taken_username_and_weak_password(self):
        get_user_model().objects.create_user(username="Taken", password="strong-pass-123")
        taken = self.register("taken", "strong-pass-123")
        self.assertEqual(taken.status_code, 400)
        self.assertIn("занят", taken.json()["error"])
        weak = self.register("someone", "123")
        self.assertEqual(weak.status_code, 400)
        bad_name = self.register("bad name!", "strong-pass-123")
        self.assertEqual(bad_name.status_code, 400)
        empty = self.register("", "")
        self.assertEqual(empty.status_code, 400)
        self.assertFalse(get_user_model().objects.filter(username="someone").exists())

    def test_register_keeps_guest_progress(self):
        self.client.post(reverse("api_stage_start", args=[self._slug()]))
        self.assertTrue(self.answer(16))
        response = self.register("guest-turned-student", "strong-pass-123")
        self.assertEqual(response.status_code, 201)
        record = StudentProgress.objects.get(user__username="guest-turned-student")
        self.assertEqual(record.passed, [1])
        self.assertEqual(record.best["1"], 80)

    def send_feedback(self, message, category="bug", **extra):
        return self.client.post(
            reverse("api_feedback"),
            data=json.dumps({"message": message, "category": category, **extra}),
            content_type="application/json",
        )

    def test_student_feedback_and_staff_reply(self):
        student = get_user_model().objects.create_user(username="reporter", password="strong-pass-123")
        self.client.force_login(student)
        response = self.send_feedback("Кнопка не работает на телефоне", page="/stage/x/test")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["item"]["status"], "new")
        self.assertEqual(self.client.get(reverse("api_admin_feedback")).status_code, 403)
        item = Feedback.objects.get()
        self.assertEqual(item.user, student)

        staff = get_user_model().objects.create_user(
            username="support", password="strong-pass-123", is_staff=True
        )
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("api_bootstrap")).json()["feedback_new"], 1)
        listing = self.client.get(reverse("api_admin_feedback")).json()
        self.assertEqual(listing["counts"]["new"], 1)
        self.assertEqual(listing["items"][0]["user"]["username"], "reporter")
        reply = self.client.post(
            reverse("api_admin_feedback_update", args=[item.pk]),
            data=json.dumps({"reply": "Исправили, спасибо!"}),
            content_type="application/json",
        )
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.json()["item"]["status"], "answered")

        self.client.force_login(student)
        mine = self.client.get(reverse("api_feedback")).json()["items"]
        self.assertEqual(mine[0]["reply"], "Исправили, спасибо!")
        self.assertNotIn("user", mine[0])

    def test_guest_feedback_is_validated_and_limited(self):
        self.assertEqual(self.send_feedback("hi").status_code, 400)
        self.assertEqual(self.send_feedback("x" * 2001).status_code, 400)
        for _ in range(5):
            self.assertEqual(self.send_feedback("Нашёл ошибку", contact="@tg").status_code, 201)
        self.assertEqual(self.send_feedback("Ещё одна ошибка").status_code, 429)
        self.assertEqual(len(self.client.get(reverse("api_feedback")).json()["items"]), 5)
        self.client.logout()
        other = self.client_class()
        self.assertEqual(other.get(reverse("api_feedback")).json()["items"], [])

    def make_result(self, user, score, passed, days_ago=0, order=1):
        from datetime import timedelta
        from django.utils import timezone
        result = StageResult.objects.create(
            user=user, stage=Stage.objects.get(order=order), score=score,
            correct=score // 5, total=20, passed=passed,
        )
        if days_ago:
            StageResult.objects.filter(pk=result.pk).update(
                created_at=timezone.now() - timedelta(days=days_ago)
            )
        return result

    def test_leaderboard_ranks_students_and_hides_ids(self):
        User = get_user_model()
        ann = User.objects.create_user(username="ann", password="strong-pass-123")
        bob = User.objects.create_user(username="bob", password="strong-pass-123")
        boss = User.objects.create_user(username="boss", password="strong-pass-123", is_staff=True)
        self.make_result(ann, 100, True)
        self.make_result(bob, 50, False)
        self.make_result(bob, 100, True, days_ago=30)
        self.make_result(boss, 100, True)
        StageResult.objects.create(
            user=bob, stage=Stage.objects.get(order=1), score=100, correct=20,
            total=20, passed=False, is_practice=True,
        )

        self.client.force_login(bob)
        data = self.client.get(reverse("api_leaderboard")).json()
        names = [row["username"] for row in data["rows"]]
        self.assertNotIn("boss", names)
        self.assertEqual(names, ["bob", "ann"])
        self.assertEqual([row["place"] for row in data["rows"]], [1, 2])
        self.assertTrue(data["me"]["is_me"])
        self.assertNotIn("user_id", data["rows"][0])

        week = self.client.get(reverse("api_leaderboard") + "?period=week").json()
        self.assertEqual([row["username"] for row in week["rows"]], ["ann", "bob"])
        self.assertEqual(week["rows"][1]["xp"], 10 * 10 + 50)

        mail = User.objects.create_user(username="kid@example.com", password="strong-pass-123")
        self.make_result(mail, 10, False)
        public = self.client_class().get(reverse("api_leaderboard")).json()
        self.assertIn("kid", [row["username"] for row in public["rows"]])
        self.assertNotIn("example.com", json.dumps(public))

        self.client.force_login(boss)
        staff_view = self.client.get(reverse("api_leaderboard")).json()
        self.assertIn("user_id", staff_view["rows"][0])
        self.assertIn("kid@example.com", [row["username"] for row in staff_view["rows"]])

    def test_staff_resets_student_password(self):
        User = get_user_model()
        student = User.objects.create_user(username="forgetful", password="strong-pass-123")
        other_staff = User.objects.create_user(username="helper", password="strong-pass-123", is_staff=True)
        staff = User.objects.create_user(username="teacher", password="strong-pass-123", is_staff=True)
        url = reverse("api_admin_reset_password", args=[student.pk])

        self.client.force_login(student)
        self.assertEqual(self.client.post(url).status_code, 403)

        student_client = self.client_class()
        student_client.force_login(student)
        self.client.force_login(staff)
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        new_password = response.json()["password"]
        student.refresh_from_db()
        self.assertTrue(student.check_password(new_password))
        self.assertFalse(student.check_password("strong-pass-123"))
        self.assertFalse(student_client.get(reverse("api_bootstrap")).json()["user"]["is_authenticated"])

        blocked = self.client.post(reverse("api_admin_reset_password", args=[other_staff.pk]))
        self.assertEqual(blocked.status_code, 403)

    def test_student_changes_own_password(self):
        user = get_user_model().objects.create_user(username="changer", password="strong-pass-123")
        self.client.force_login(user)
        url = reverse("api_change_password")
        wrong = self.client.post(url, data=json.dumps({"old_password": "nope", "new_password": "Another-pass-456"}), content_type="application/json")
        self.assertEqual(wrong.status_code, 400)
        weak = self.client.post(url, data=json.dumps({"old_password": "strong-pass-123", "new_password": "123"}), content_type="application/json")
        self.assertEqual(weak.status_code, 400)
        ok = self.client.post(url, data=json.dumps({"old_password": "strong-pass-123", "new_password": "Another-pass-456"}), content_type="application/json")
        self.assertEqual(ok.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password("Another-pass-456"))
        self.assertTrue(self.client.get(reverse("api_bootstrap")).json()["user"]["is_authenticated"])

    def test_exam_tickets_are_served(self):
        data = self.client.get(reverse("api_exam_tickets")).json()
        self.assertEqual(len(data["tickets"]), 15)
        self.assertTrue(all(len(ticket["questions"]) == 5 for ticket in data["tickets"]))
        self.assertEqual(data["tickets"][0]["number"], 1)

    def test_admin_api_is_available_for_staff_only(self):
        pupil = get_user_model().objects.create_user(username="report-pupil", password="strong-pass-123")
        student = get_user_model().objects.create_user(username="report-student", password="strong-pass-123")
        staff = get_user_model().objects.create_user(
            username="report-staff", password="strong-pass-123", is_staff=True
        )
        StudentProgress.objects.create(user=pupil, passed=[1, 2], best={"1": 100, "2": 85})
        hard_id = StageQuestion.objects.filter(stage__order=1, is_active=True).first().pk
        # Five answers: a question counts as hard only with enough data.
        for _ in range(5):
            StageResult.objects.create(
                user=pupil, stage=Stage.objects.get(order=1),
                score=100, correct=20, total=20, passed=True, duration_seconds=300,
                details=[{
                    "question_id": hard_id,
                    "kind": "single",
                    "text_ru": "Сложный вопрос",
                    "text_ky": "",
                    "topic": "Тестовая тема",
                    "is_correct": False,
                    "selected": ["a"],
                    "correct": ["b"],
                }],
            )
        self.client.force_login(student)
        self.assertEqual(self.client.get(reverse("api_admin_analytics")).status_code, 403)

        self.client.force_login(staff)
        response = self.client.get(reverse("api_admin_analytics"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(any(row["username"] == "report-pupil" for row in data["students"]))
        self.assertEqual(data["kpis"]["avg_progress"], 8)
        self.assertEqual(data["kpis"]["students"], 2)
        self.assertIn("activity", data)
        self.assertIn("scores", data)
        self.assertIn("stages", data)
        self.assertEqual(data["hard_questions"][0]["question_id"], hard_id)
        self.assertEqual(data["hard_questions"][0]["correct_rate"], 0)
        self.assertEqual(data["weak_topics"][0]["topic"], "Тестовая тема")
        self.assertEqual(data["kpis"]["average_duration"], 300)

        filtered = self.client.get(reverse("api_admin_analytics") + "?status=new")
        self.assertEqual(
            [row["username"] for row in filtered.json()["students"]],
            ["report-student"],
        )

        detail = self.client.get(reverse("api_admin_student", args=[pupil.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["student"]["username"], "report-pupil")
        self.assertEqual(detail.json()["weak_topics"][0]["topic"], "Тестовая тема")
        self.assertEqual(detail.json()["results"][0]["duration"], "5:00")

        exported = self.client.get(reverse("api_admin_export"))
        self.assertEqual(exported.status_code, 200)
        self.assertIn("students-progress.csv", exported["Content-Disposition"])
        csv_text = exported.content.decode("utf-8-sig")
        self.assertIn("Среднее время, сек", csv_text)
        self.assertIn("report-pupil", csv_text)

    def answer(self, correct_count):
        return self.submit_answer(correct_count)["result"]["passed"]

    def submit_answer(self, correct_count):
        attempt = self.client.session[SESSION_ATTEMPT_KEY]
        answers = {}
        for index, item in enumerate(attempt["questions"]):
            question_id = str(item["id"])
            if index < correct_count:
                answers[question_id] = item["correct"]
            else:
                wrong = next(
                    option["key"] for option in item["options"]
                    if option["key"] not in item["correct"]
                )
                answers[question_id] = [wrong]
        response = self.client.post(
            reverse("api_stage_submit", args=[self._slug()]),
            data=json.dumps({"answers": answers}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def _slug(self):
        return Stage.objects.get(order=1).slug


class ArenaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_stages", "--reset", verbosity=0)
        call_command("import_stage_questions", "--stage", "1", "--reset", verbosity=0)

    def setUp(self):
        users = get_user_model().objects
        self.alice = users.create_user(username="alice", password="strong-pass-123")
        self.bob = users.create_user(username="bob@mail.com", password="strong-pass-123")

    def post(self, name, args=None, body=None):
        return self.client.post(
            reverse(name, args=args or []), data=json.dumps(body or {}), content_type="application/json"
        )

    def test_daily_question_is_the_same_and_answered_once(self):
        first = self.client.get(reverse("api_daily")).json()
        self.assertNotIn("correct", first["question"])
        self.assertEqual(self.post("api_daily", body={"answer": ["a"]}).status_code, 401)

        self.client.force_login(self.alice)
        again = self.client.get(reverse("api_daily")).json()
        self.assertEqual(first["question"]["id"], again["question"]["id"])
        daily = DailyQuestion.objects.get()
        correct = daily.snapshot["correct"]
        answered = self.post("api_daily", body={"answer": correct})
        self.assertEqual(answered.status_code, 200)
        data = answered.json()
        self.assertTrue(data["answer"]["is_correct"])
        self.assertEqual(data["question"]["correct"], correct)
        self.assertEqual(data["gamification"]["xp"], XP_DAILY_CORRECT)
        self.assertEqual(data["gamification"]["streak"], 1)
        self.assertEqual(self.post("api_daily", body={"answer": correct}).status_code, 409)

    def play(self, user, duel_id, correct_count):
        self.client.force_login(user)
        start = self.post("api_duel_start", [duel_id])
        self.assertEqual(start.status_code, 200)
        self.assertNotIn("correct", start.json()["questions"][0])
        duel = Duel.objects.get(pk=duel_id)
        answers = {}
        for index, item in enumerate(duel.questions):
            if index < correct_count:
                answers[str(item["id"])] = item["correct"]
            else:
                answers[str(item["id"])] = [
                    next(o["key"] for o in item["options"] if o["key"] not in item["correct"])
                ]
        return self.post("api_duel_submit", [duel_id], {"answers": answers})

    def test_duel_flow_gives_xp_to_the_winner(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.post("api_duels", body={"opponent": self.alice.pk}).status_code, 400)
        created = self.post("api_duels", body={"opponent": self.bob.pk})
        self.assertEqual(created.status_code, 201)
        duel = created.json()["duel"]
        self.assertEqual(duel["total"], 10)
        self.assertEqual(duel["rival"]["username"], "bob")  # e-mail domain hidden

        mine = self.play(self.alice, duel["id"], 8).json()["duel"]
        self.assertEqual(mine["status"], "pending")
        self.assertEqual(mine["me"]["correct"], 8)
        self.assertEqual(len(mine["review"]), 10)

        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(reverse("api_bootstrap")).json()["duels_my_turn"], 1)
        listed = self.client.get(reverse("api_duels")).json()["active"][0]
        self.assertIsNone(listed["them"]["correct"])  # no peeking before playing

        result = self.play(self.bob, duel["id"], 5).json()
        self.assertEqual(result["duel"]["outcome"], "loss")
        self.assertEqual(result["gamification"]["xp"], XP_DUEL_PLAYED)
        self.assertEqual(self.post("api_duel_submit", [duel["id"]], {"answers": {}}).status_code, 409)

        self.client.force_login(self.alice)
        alice = self.client.get(reverse("api_duel_detail", args=[duel["id"]])).json()["duel"]
        self.assertEqual(alice["outcome"], "win")
        board = self.client.get(reverse("api_leaderboard")).json()["rows"]
        self.assertEqual(board[0]["username"], "alice")
        self.assertEqual(board[0]["xp"], XP_DUEL_PLAYED + XP_DUEL_WIN)
        self.assertIn("Дуэлянт", [badge["name"] for badge in board[0]["badges"]])

    def test_outsider_cannot_see_or_play_a_duel(self):
        self.client.force_login(self.alice)
        duel_id = self.post("api_duels", body={"opponent": self.bob.pk}).json()["duel"]["id"]
        stranger = get_user_model().objects.create_user(username="eve", password="strong-pass-123")
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(reverse("api_duel_detail", args=[duel_id])).status_code, 404)
        self.assertEqual(self.post("api_duel_start", [duel_id]).status_code, 404)

    def test_opponent_can_decline(self):
        self.client.force_login(self.alice)
        duel_id = self.post("api_duels", body={"opponent": self.bob.pk}).json()["duel"]["id"]
        self.assertEqual(self.post("api_duel_decline", [duel_id]).status_code, 409)
        self.client.force_login(self.bob)
        self.assertEqual(self.post("api_duel_decline", [duel_id]).json()["duel"]["status"], "declined")

    def test_badges_list_shows_locked_and_earned(self):
        self.client.force_login(self.alice)
        badges = self.client.get(reverse("api_bootstrap")).json()["gamification"]["badges"]
        self.assertEqual(len(badges), 10)
        self.assertFalse(any(badge["earned"] for badge in badges))


class ProfileAndRankTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_stages", "--reset", verbosity=0)

    def test_rank_titles(self):
        from .gamification import rank_for

        self.assertEqual(rank_for(1)["title"], "Бронза III")
        self.assertEqual(rank_for(3)["title"], "Бронза I")
        self.assertEqual(rank_for(4)["title"], "Серебро III")
        self.assertEqual(rank_for(18)["title"], "Мастер I")
        self.assertEqual(rank_for(40)["title"], "Грандмастер")

    def test_public_profile_hides_email_domain(self):
        student = get_user_model().objects.create_user(
            username="kid@gmail.com", password="strong-pass-123", first_name="Айбек"
        )
        data = self.client.get(reverse("api_student_profile", args=[student.pk])).json()
        self.assertEqual(data["student"]["username"], "kid")
        self.assertEqual(data["student"]["display_name"], "Айбек")
        self.assertEqual(len(data["stages"]), 13)
        self.assertEqual(data["duels"]["played"], 0)
        self.assertNotIn("email", data["student"])
        self.assertFalse(data["can_challenge"])

    def test_assignment_answers_are_for_staff_only(self):
        stage = Stage.objects.get(order=1)
        if not stage.assignments.exists():
            StageAssignment.objects.create(stage=stage, title_ru="Задача", hint_ru="h", answer_ru="a")
        student = self.client.get(reverse("api_stage_detail", args=[stage.slug])).json()
        self.assertNotIn("answer", student["assignments"][0])
        self.assertNotIn("hint", student["assignments"][0])
        teacher = get_user_model().objects.create_user(username="t", password="strong-pass-123", is_staff=True)
        self.client.force_login(teacher)
        staff = self.client.get(reverse("api_stage_detail", args=[stage.slug])).json()
        self.assertIn("answer", staff["assignments"][0])


class QuestionBankTests(TestCase):
    """The bank must stay simple: one answer per question and no duplicates."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_stages", "--reset", verbosity=0)

    def test_bank_files_have_no_multiple_choice_or_duplicates(self):
        from .management.commands.import_stage_questions import load_bank, parse_item, question_key

        seen = {}
        for stage in Stage.objects.order_by("order"):
            items = load_bank(stage)
            self.assertGreaterEqual(len(items), stage.questions_per_attempt * 2.5, stage.order)
            for index, item in enumerate(items, 1):
                question = parse_item(stage, item, index)
                self.assertNotEqual(question.kind, "multiple", f"этап {stage.order}, вопрос {index}")
                key = question_key(question.text_ru, question.code)
                self.assertNotIn(key, seen, f"этап {stage.order}, вопрос {index} повторяет {seen.get(key)}")
                seen[key] = (stage.order, index)

    def test_sync_disables_removed_questions_without_deleting(self):
        call_command("import_stage_questions", "--stage", "3", "--reset", verbosity=0)
        stage = Stage.objects.get(order=3)
        extra = StageQuestion.objects.filter(stage=stage).first()
        extra.pk = None
        extra.text_ru = "Старый вопрос, которого больше нет в файле"
        extra.save()
        call_command("sync_question_bank", "--stage", "3", stdout=open("/dev/null", "w"))
        extra.refresh_from_db()
        self.assertFalse(extra.is_active)
        self.assertEqual(StageQuestion.objects.filter(stage=stage, is_active=True).count(), 57)


class AutoCheckTests(TestCase):
    """Every practice task's examples must accept its reference answer."""

    def test_reference_answers_pass_their_checks(self):
        import importlib.util

        path = settings.BASE_DIR / "frontend" / "src" / "autocheck" / "harness.py"
        spec = importlib.util.spec_from_file_location("harness", path)
        harness = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(harness)
        call_command("seed_stages", "--reset", verbosity=0)
        tasks = StageAssignment.objects.select_related("stage")
        self.assertEqual(tasks.count(), 91)
        for task in tasks:
            label = f"{task.stage.order}.{task.order}"
            self.assertTrue(task.checks, label)
            for lang in ("ru", "ky"):
                code = getattr(task, f"answer_{lang}")
                if lang == "ky" and "..." in code:
                    continue  # shortened Kyrgyz answers are not full programs
                result = harness.check(code, task.checks, lang)
                self.assertIsNot(result["passed"], False, f"{label} {lang}: {result}")
        wrong = harness.check("print(1 / 0)", {"cases": [{"output": ["20"]}]})
        self.assertFalse(wrong["passed"])
        self.assertEqual(wrong["cases"][0]["problems"][0]["kind"], "error")
        greedy = harness.check("input()\ninput()", {"cases": [{"input": ["1"]}]})
        self.assertEqual(greedy["cases"][0]["problems"], [{"kind": "input"}])


class ClassroomTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_stages", "--reset", verbosity=0)

    def setUp(self):
        users = get_user_model().objects
        self.pupil = users.create_user(username="pupil", password="strong-pass-123", first_name="Аза")
        self.teacher = users.create_user(username="teacher", password="strong-pass-123", is_staff=True)
        self.task = StageAssignment.objects.filter(stage__order=1).order_by("order").first()
        self.locked = StageAssignment.objects.filter(stage__order=5).first()

    def post(self, name, args=None, body=None):
        return self.client.post(
            reverse(name, args=args or []), data=json.dumps(body or {}), content_type="application/json"
        )

    def test_student_submits_teacher_grades_and_xp_is_given(self):
        self.client.force_login(self.pupil)
        overview = self.client.get(reverse("api_practice")).json()
        self.assertEqual(len(overview["stages"]), 13)
        self.assertNotIn("answer", overview["stages"][0]["tasks"][0])
        self.assertEqual(self.post("api_practice_task", [self.task.pk], {"code": "  "}).status_code, 400)
        self.assertEqual(self.post("api_practice_task", [self.locked.pk], {"code": "x"}).status_code, 403)
        sent = self.post("api_practice_task", [self.task.pk], {"code": "print('Привет')"})
        self.assertEqual(sent.json()["task"]["submission"]["status"], "submitted")

        self.assertEqual(self.client.get(reverse("api_admin_practice")).status_code, 403)
        self.client.force_login(self.teacher)
        queue = self.client.get(reverse("api_admin_practice")).json()
        self.assertEqual(queue["counts"]["submitted"], 1)
        submission_id = queue["items"][0]["id"]
        self.assertIn("answer", queue["items"][0]["task"])
        url = "api_admin_practice_grade"
        self.assertEqual(self.post(url, [submission_id], {"status": "returned"}).status_code, 400)
        self.post(url, [submission_id], {"status": "returned", "teacher_comment": "Добавь запятую"})

        self.client.force_login(self.pupil)
        boot = self.client.get(reverse("api_bootstrap")).json()
        self.assertEqual(boot["practice"]["returned"], 1)
        again = self.post("api_practice_task", [self.task.pk], {"code": "print('Привет, мир')"}).json()
        self.assertEqual(again["task"]["submission"]["attempts"], 2)

        self.client.force_login(self.teacher)
        self.assertEqual(self.post(url, [submission_id], {"status": "accepted", "grade": 7}).status_code, 400)
        self.post(url, [submission_id], {"status": "accepted", "grade": 5, "teacher_comment": "Молодец"})
        self.client.force_login(self.pupil)
        gamification = self.client.get(reverse("api_bootstrap")).json()["gamification"]
        self.assertEqual(gamification["xp"], 60)
        practice = next(b for b in gamification["badges"] if b["code"] == "practice")
        self.assertEqual(practice["tier"], 1)
        self.assertEqual(self.post("api_practice_task", [self.task.pk], {"code": "x"}).status_code, 409)

    def test_announcements_only_teacher_can_post(self):
        self.client.force_login(self.pupil)
        self.assertEqual(self.post("api_announcements", body={"text": "Привет"}).status_code, 403)
        self.client.force_login(self.teacher)
        item = self.post("api_announcements", body={"text": "Завтра экзамен"}).json()["item"]
        self.assertEqual(self.client.get(reverse("api_announcements")).json()["items"][0]["text"], "Завтра экзамен")
        self.post("api_announcement_hide", [item["id"]])
        self.assertEqual(self.client.get(reverse("api_announcements")).json()["items"], [])

    def test_certificate_needs_all_stages(self):
        self.client.force_login(self.pupil)
        self.assertFalse(self.client.get(reverse("api_certificate")).json()["eligible"])
        StudentProgress.objects.create(
            user=self.pupil, passed=list(range(1, 14)), best={str(n): 90 for n in range(1, 14)}
        )
        data = self.client.get(reverse("api_certificate")).json()
        self.assertTrue(data["eligible"])
        self.assertEqual(data["name"], "Аза")
        self.assertEqual(data["average"], 90)

    def test_videos_teacher_adds_students_watch(self):
        self.assertEqual(self.client.get(reverse("api_videos")).status_code, 401)
        body = {"title": "Django, часть 1", "url": "https://youtu.be/G-m4E9DcK74?si=abc"}
        self.client.force_login(self.pupil)
        self.assertEqual(self.post("api_videos", body=body).status_code, 403)
        self.client.force_login(self.teacher)
        item = self.post("api_videos", body=body).json()["item"]
        self.assertEqual(item["youtube_id"], "G-m4E9DcK74")
        same = {"title": "Ещё раз", "url": "https://www.youtube.com/watch?list=x&v=G-m4E9DcK74"}
        self.assertEqual(self.post("api_videos", body=same).status_code, 409)
        for url in ("https://evil.com/watch?v=G-m4E9DcK74", "https://youtu.be/short", ""):
            self.assertEqual(self.post("api_videos", body={"title": "x", "url": url}).status_code, 400)
        self.client.force_login(self.pupil)
        self.assertEqual(len(self.client.get(reverse("api_videos")).json()["items"]), 1)
        self.assertEqual(self.post("api_video_hide", [item["id"]]).status_code, 403)
        self.client.force_login(self.teacher)
        self.post("api_video_hide", [item["id"]])
        self.assertEqual(self.client.get(reverse("api_videos")).json()["items"], [])

    def test_hint_caps_grade_at_four(self):
        self.client.force_login(self.pupil)
        task = self.client.get(reverse("api_practice_task", args=[self.task.pk])).json()["task"]
        self.assertTrue(task["has_hint"])
        self.assertNotIn("hint", task)
        self.assertEqual(self.post("api_practice_hint", [self.locked.pk]).status_code, 403)
        opened = self.post("api_practice_hint", [self.task.pk]).json()["task"]
        self.assertTrue(opened["hint_used"])
        self.assertEqual(opened["max_grade"], 4)
        self.assertTrue(opened["hint"])
        self.post("api_practice_task", [self.task.pk], {"code": "print('Привет')"})

        self.client.force_login(self.teacher)
        item = self.client.get(reverse("api_admin_practice")).json()["items"][0]
        self.assertTrue(item["hint_used"])
        url = "api_admin_practice_grade"
        self.assertEqual(self.post(url, [item["id"]], {"status": "accepted", "grade": 5}).status_code, 400)
        self.assertEqual(self.post(url, [item["id"]], {"status": "accepted", "grade": 4}).status_code, 200)
        self.client.force_login(self.pupil)
        self.assertEqual(self.client.get(reverse("api_bootstrap")).json()["gamification"]["xp"], 40)

    def test_sending_work_keeps_the_streak(self):
        self.client.force_login(self.pupil)
        before = self.client.get(reverse("api_bootstrap")).json()["gamification"]
        self.assertEqual((before["streak"], before["active_today"], len(before["week"])), (0, False, 7))
        self.post("api_practice_task", [self.task.pk], {"code": "print(1)"})
        after = self.client.get(reverse("api_bootstrap")).json()["gamification"]
        self.assertEqual((after["streak"], after["best_streak"], after["active_today"]), (1, 1, True))
        self.assertEqual(after["xp"], 0)

    def test_final_project_gallery_and_likes(self):
        body = {"title": "Камень, ножницы, бумага", "description": "Игра с компьютером до трёх побед.",
                "code": "print('игра')", "sample_input": "камень"}
        self.client.force_login(self.pupil)
        self.assertFalse(self.client.get(reverse("api_project")).json()["unlocked"])
        self.assertEqual(self.post("api_project", body=body).status_code, 403)
        StudentProgress.objects.create(user=self.pupil, passed=list(range(1, 13)), best={})
        self.assertEqual(self.post("api_project", body={**body, "description": "мало"}).status_code, 400)
        project = self.post("api_project", body=body).json()["project"]
        self.assertEqual(project["status"], "submitted")
        self.assertEqual(self.client.get(reverse("api_gallery")).json()["items"], [])

        self.client.force_login(self.teacher)
        self.assertEqual(self.client.get(reverse("api_bootstrap")).json()["practice"]["pending"], 1)
        queue = self.client.get(reverse("api_admin_projects")).json()
        self.assertEqual(queue["counts"]["submitted"], 1)
        self.post("api_admin_project_grade", [project["id"]], {"status": "accepted", "grade": 5})

        self.client.force_login(self.pupil)
        self.assertEqual(self.client.get(reverse("api_bootstrap")).json()["gamification"]["xp"], 200)
        self.assertEqual(self.post("api_project", body=body).status_code, 409)
        self.assertEqual(self.post("api_project_like", [project["id"]]).status_code, 400)
        self.client.force_login(self.teacher)
        self.assertEqual(self.post("api_project_like", [project["id"]]).json(), {"likes": 1, "liked": True})
        shown = self.client.get(reverse("api_gallery")).json()["items"][0]
        self.assertEqual((shown["likes"], shown["liked"], shown["title"]), (1, True, body["title"]))
        self.assertNotIn("teacher_comment", shown)
        self.assertEqual(self.post("api_project_like", [project["id"]]).json()["liked"], False)


import hashlib
import hmac
import time
from unittest import mock

from django.test import override_settings

from .models import Profile

BOT_TOKEN = "123456:TEST-token-for-tests"


def signed(token=BOT_TOKEN, **fields):
    data = {"id": 777, "first_name": "Аза", "username": "aza_kg", "auth_date": int(time.time()), **fields}
    check = "\n".join(f"{key}={data[key]}" for key in sorted(data))
    secret = hashlib.sha256(token.encode()).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return data


@override_settings(TELEGRAM_BOT_TOKEN=BOT_TOKEN, TELEGRAM_BOT_USERNAME="academy_test_bot")
class TelegramTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_stages", "--reset", verbosity=0)

    def post(self, name, body=None, args=None):
        return self.client.post(
            reverse(name, args=args or []), data=json.dumps(body or {}), content_type="application/json"
        )

    def test_forged_and_old_logins_are_rejected(self):
        self.assertEqual(self.post("api_telegram_auth", signed(token="999:other")).status_code, 400)
        self.assertEqual(self.post("api_telegram_auth", {**signed(), "first_name": "Хакер"}).status_code, 400)
        old = signed(auth_date=int(time.time()) - 3 * 24 * 3600)
        self.assertEqual(self.post("api_telegram_auth", old).status_code, 400)
        self.assertFalse(get_user_model().objects.exists())

    @mock.patch("stages.telegram.api_call")
    def test_sign_up_link_and_notify_on_grade(self, api_call):
        boot = self.client.get(reverse("api_bootstrap")).json()
        self.assertEqual(boot["telegram_bot"], "academy_test_bot")
        created = self.post("api_telegram_auth", signed())
        self.assertEqual(created.status_code, 201)
        user = get_user_model().objects.get(profile__telegram_id=777)
        self.assertEqual((user.username, user.first_name), ("aza_kg", "Аза"))
        self.assertFalse(user.has_usable_password())
        me = self.client.get(reverse("api_bootstrap")).json()["user"]
        self.assertEqual(me["telegram"], {"linked": True, "username": "aza_kg", "notify": True})
        # Without a password the account cannot drop Telegram, but may set a password.
        self.assertEqual(self.client.delete(reverse("api_telegram_settings")).status_code, 400)
        self.assertEqual(self.post("api_change_password", {"new_password": "Fresh-pass-2024"}).status_code, 200)

        self.client.logout()
        again = self.post("api_telegram_auth", signed())
        self.assertEqual(again.status_code, 200)
        self.assertEqual(get_user_model().objects.count(), 1)

        other = get_user_model().objects.create_user(username="other", password="strong-pass-123")
        self.client.force_login(other)
        self.assertEqual(self.post("api_telegram_auth", signed()).status_code, 409)

        user.refresh_from_db()
        self.client.force_login(user)
        self.post("api_lang", {"lang": "ky"})
        task = StageAssignment.objects.filter(stage__order=1).order_by("order").first()
        sent = self.post("api_practice_task", {"code": "print(1)"}, [task.pk])
        self.assertEqual(sent.status_code, 200, sent.content)
        teacher = get_user_model().objects.create_user(username="t", password="strong-pass-123", is_staff=True)
        self.client.force_login(teacher)
        submission = PracticeSubmission.objects.get(user=user)
        api_call.reset_mock()
        self.post("api_admin_practice_grade", {"status": "accepted", "grade": 5, "teacher_comment": "Жакшы"}, [submission.pk])
        method, payload = api_call.call_args.args
        self.assertEqual((method, payload["chat_id"]), ("sendMessage", 777))
        self.assertIn("Баа: 5", payload["text"])
        self.assertIn("Жакшы", payload["text"])

        self.client.force_login(user)
        self.post("api_telegram_settings", {"notify": False})
        api_call.reset_mock()
        self.client.force_login(teacher)
        self.post("api_admin_practice_grade", {"status": "returned", "teacher_comment": "ещё"}, [submission.pk])
        api_call.assert_not_called()
        self.client.force_login(user)
        self.assertEqual(self.client.delete(reverse("api_telegram_settings")).status_code, 200)
        self.assertIsNone(Profile.objects.get(user=user).telegram_id)

    @mock.patch("stages.telegram.api_call", side_effect=OSError("network down"))
    def test_grading_works_when_telegram_is_down(self, _):
        pupil = get_user_model().objects.create_user(username="p", password="strong-pass-123")
        Profile.objects.create(user=pupil, telegram_id=1)
        task = StageAssignment.objects.filter(stage__order=1).first()
        item = PracticeSubmission.objects.create(user=pupil, assignment=task, code="print(1)")
        teacher = get_user_model().objects.create_user(username="t", password="strong-pass-123", is_staff=True)
        self.client.force_login(teacher)
        response = self.post("api_admin_practice_grade", {"status": "accepted", "grade": 4}, [item.pk])
        self.assertEqual(response.status_code, 200)
