import json
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Answer, Attempt, ClassRoom, Enrollment, Exam, Profile, Question


class ExamSystemTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user("teacher", password="teacher12345")
        Profile.objects.create(user=self.teacher, role=Profile.Role.TEACHER)
        self.student = User.objects.create_user("student", password="student12345")
        Profile.objects.create(user=self.student, role=Profile.Role.STUDENT)
        self.other = User.objects.create_user("other", password="other12345")
        Profile.objects.create(user=self.other, role=Profile.Role.STUDENT)
        self.classroom = ClassRoom.objects.create(
            name="کلاس تست", subject="برنامه‌نویسی", teacher=self.teacher
        )
        Enrollment.objects.create(classroom=self.classroom, student=self.student)
        self.exam = Exam.objects.create(
            title="آزمون تست",
            subject="برنامه‌نویسی",
            duration_minutes=30,
            pass_percentage=50,
            is_published=True,
            created_by=self.teacher,
            classroom=self.classroom,
        )
        self.q1 = Question.objects.create(
            exam=self.exam,
            text="۲+۲؟",
            option_a="۳",
            option_b="۴",
            option_c="۵",
            option_d="۶",
            correct_option="B",
            points=2,
            order=1,
        )
        self.q2 = Question.objects.create(
            exam=self.exam,
            text="پایتخت ایران؟",
            option_a="تهران",
            option_b="مشهد",
            option_c="اصفهان",
            option_d="شیراز",
            correct_option="A",
            points=1,
            order=2,
        )

    def test_home_and_exam_list_render(self):
        # Anonymous visitors do not see class exams; enrolled students do.
        self.assertNotContains(self.client.get(reverse("home")), "آزمون تست")
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("home")), "آزمون تست")
        self.assertContains(self.client.get(reverse("exam_list")), "آزمون تست")

    def test_student_can_take_and_submit_exam(self):
        self.client.login(username="student", password="student12345")
        response = self.client.post(reverse("start_exam", args=[self.exam.pk]))
        attempt = Attempt.objects.get(student=self.student, exam=self.exam)
        self.assertRedirects(response, reverse("take_exam", args=[attempt.pk]))

        response = self.client.post(
            reverse("autosave_answer", args=[attempt.pk]),
            data=json.dumps({"question_id": self.q1.pk, "selected_option": "B"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Answer.objects.get(attempt=attempt, question=self.q1).selected_option, "B")

        response = self.client.post(
            reverse("submit_exam", args=[attempt.pk]),
            {f"question_{self.q1.pk}": "B", f"question_{self.q2.pk}": "B"},
        )
        attempt.refresh_from_db()
        self.assertRedirects(response, reverse("attempt_result", args=[attempt.pk]))
        self.assertEqual(attempt.score, 2)
        self.assertEqual(attempt.total_score, 3)
        self.assertTrue(attempt.passed)

    def test_correct_answer_is_not_exposed_during_exam(self):
        attempt = Attempt.objects.create(exam=self.exam, student=self.student)
        self.client.login(username="student", password="student12345")
        response = self.client.get(reverse("take_exam", args=[attempt.pk]))
        self.assertNotContains(response, "correct_option")
        self.assertNotContains(response, "پاسخ درست")

    def test_expired_attempt_is_auto_graded(self):
        attempt = Attempt.objects.create(exam=self.exam, student=self.student)
        Attempt.objects.filter(pk=attempt.pk).update(
            started_at=timezone.now() - timedelta(minutes=31)
        )
        Answer.objects.create(attempt=attempt, question=self.q1, selected_option="B")
        self.client.login(username="student", password="student12345")
        response = self.client.get(reverse("take_exam", args=[attempt.pk]))
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, Attempt.Status.EXPIRED)
        self.assertEqual(attempt.score, 2)
        self.assertRedirects(response, reverse("attempt_result", args=[attempt.pk]))

    def test_student_cannot_access_teacher_area(self):
        self.client.login(username="student", password="student12345")
        response = self.client.get(reverse("teacher_exam_create"))
        self.assertRedirects(response, reverse("dashboard"))

    def test_teacher_can_create_exam_and_question(self):
        self.client.login(username="teacher", password="teacher12345")
        response = self.client.post(
            reverse("teacher_exam_create"),
            {
                "title": "آزمون جدید",
                "subject": "شبکه",
                "description": "توضیح",
                "instructions": "راهنما",
                "duration_minutes": 15,
                "pass_percentage": 60,
                "shuffle_questions": "on",
                "show_answers_after_submit": "on",
            },
        )
        exam = Exam.objects.get(title="آزمون جدید")
        self.assertRedirects(response, reverse("teacher_exam_manage", args=[exam.pk]))

        response = self.client.post(
            reverse("teacher_question_create", args=[exam.pk]),
            {
                "text": "سؤال جدید؟",
                "option_a": "الف",
                "option_b": "ب",
                "option_c": "ج",
                "option_d": "د",
                "correct_option": "A",
                "explanation": "",
                "points": 1,
                "difficulty": "easy",
                "order": 1,
            },
        )
        self.assertEqual(exam.questions.count(), 1)
        self.assertRedirects(response, reverse("teacher_exam_manage", args=[exam.pk]))

    def test_other_student_cannot_see_result(self):
        attempt = Attempt.objects.create(
            exam=self.exam,
            student=self.student,
            status=Attempt.Status.SUBMITTED,
            submitted_at=timezone.now(),
        )
        self.client.login(username="other", password="other12345")
        response = self.client.get(reverse("attempt_result", args=[attempt.pk]))
        self.assertRedirects(response, reverse("dashboard"))

    def test_teacher_results_and_csv(self):
        attempt = Attempt.objects.create(exam=self.exam, student=self.student)
        Answer.objects.create(attempt=attempt, question=self.q1, selected_option="B")
        Answer.objects.create(attempt=attempt, question=self.q2, selected_option="A")
        attempt.grade()
        self.client.login(username="teacher", password="teacher12345")
        self.assertContains(
            self.client.get(reverse("teacher_exam_results", args=[self.exam.pk])),
            "تحلیل سؤال‌ها",
        )
        response = self.client.get(reverse("teacher_exam_export_csv", args=[self.exam.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("student", response.content.decode("utf-8-sig"))

    def test_nav_hides_my_results_for_teacher(self):
        self.client.force_login(self.teacher)
        self.assertNotContains(
            self.client.get(reverse("dashboard")), reverse("my_results")
        )
        self.client.logout()
        self.client.force_login(self.student)
        self.assertContains(
            self.client.get(reverse("dashboard")), reverse("my_results")
        )

    def test_review_order_matches_exam_order(self):
        for index in range(3, 9):
            Question.objects.create(
                exam=self.exam,
                text=f"سؤال {index}؟",
                option_a="۱",
                option_b="۲",
                option_c="۳",
                option_d="۴",
                correct_option="A",
                order=index,
            )
        self.client.force_login(self.student)
        self.client.post(reverse("start_exam", args=[self.exam.pk]))
        attempt = Attempt.objects.get(student=self.student, exam=self.exam)
        take = self.client.get(reverse("take_exam", args=[attempt.pk]))
        seen_order = [question.pk for question in take.context["questions"]]
        self.client.post(reverse("submit_exam", args=[attempt.pk]), {})
        result = self.client.get(reverse("attempt_result", args=[attempt.pk]))
        review_order = [item["question"].pk for item in result.context["review"]]
        self.assertEqual(review_order, seen_order)


class RegistrationAndClassTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user("prof", password="test-pass-123")
        Profile.objects.create(user=self.teacher, role=Profile.Role.TEACHER)
        self.classroom = ClassRoom.objects.create(
            name="کلاس پایگاه داده", subject="پایگاه داده", teacher=self.teacher
        )
        self.exam = Exam.objects.create(
            title="آزمون کلاسی",
            subject="پایگاه داده",
            duration_minutes=30,
            is_published=True,
            created_by=self.teacher,
            classroom=self.classroom,
        )
        self.q1 = Question.objects.create(
            exam=self.exam, text="سؤال ۱؟", option_a="الف", option_b="ب",
            option_c="ج", option_d="د", correct_option="B", points=2, order=1,
        )
        self.q2 = Question.objects.create(
            exam=self.exam, text="سؤال ۲؟", option_a="الف", option_b="ب",
            option_c="ج", option_d="د", correct_option="A", points=1, order=2,
        )

    def _register(self, username, role, student_number=""):
        return self.client.post(
            reverse("register"),
            {
                "username": username,
                "first_name": "نام",
                "last_name": "خانوادگی",
                "email": "",
                "role": role,
                "student_number": student_number,
                "field_of_study": "نرم‌افزار",
                "password1": "Str0ng-pass-987",
                "password2": "Str0ng-pass-987",
            },
        )

    def test_teacher_registration_without_student_number(self):
        response = self._register("newteacher", Profile.Role.TEACHER, student_number="999")
        self.assertRedirects(response, reverse("dashboard"))
        profile = Profile.objects.get(user__username="newteacher")
        self.assertEqual(profile.role, Profile.Role.TEACHER)
        self.assertEqual(profile.student_number, "")

    def test_student_registration_requires_student_number(self):
        response = self._register("newstudent", Profile.Role.STUDENT, student_number="")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="newstudent").exists())
        response = self._register("newstudent", Profile.Role.STUDENT, student_number="40110002")
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(
            Profile.objects.get(user__username="newstudent").student_number, "40110002"
        )

    def test_teacher_creates_class_and_student_joins_via_invite(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("class_create"),
            {"name": "کلاس جدید", "subject": "شبکه", "description": ""},
        )
        classroom = ClassRoom.objects.get(name="کلاس جدید")
        self.assertRedirects(response, reverse("class_detail", args=[classroom.pk]))
        self.assertTrue(classroom.invite_code)
        detail = self.client.get(reverse("class_detail", args=[classroom.pk]))
        self.assertContains(detail, classroom.invite_path())
        self.client.logout()

        # Anonymous invite visit goes to login and returns after sign-in.
        join_url = reverse("class_join", args=[classroom.invite_code])
        response = self.client.get(join_url)
        self.assertRedirects(response, f"{reverse('login')}?next={join_url}")

        self._register("joiner", Profile.Role.STUDENT, student_number="40110003")
        response = self.client.get(join_url)
        self.assertRedirects(response, reverse("class_detail", args=[classroom.pk]))
        self.assertTrue(
            Enrollment.objects.filter(
                classroom=classroom, student__username="joiner"
            ).exists()
        )
        # Joining again is idempotent.
        self.client.get(join_url)
        self.assertEqual(classroom.enrollments.count(), 1)
        # Teacher sees the student in the class list.
        self.client.logout()
        self.client.force_login(self.teacher)
        self.assertContains(
            self.client.get(reverse("class_detail", args=[classroom.pk])), "joiner"
        )

    def test_unenrolled_student_cannot_see_or_start_class_exam(self):
        outsider = User.objects.create_user("outsider", password="test-pass-123")
        Profile.objects.create(user=outsider, role=Profile.Role.STUDENT, student_number="1")
        self.client.force_login(outsider)
        self.assertNotContains(self.client.get(reverse("exam_list")), "آزمون کلاسی")
        response = self.client.get(reverse("exam_detail", args=[self.exam.pk]))
        self.assertRedirects(response, reverse("exam_list"))
        response = self.client.post(reverse("start_exam", args=[self.exam.pk]))
        self.assertRedirects(response, reverse("exam_list"))
        self.assertFalse(Attempt.objects.filter(student=outsider).exists())

        # After joining via the invite link, the exam opens up.
        self.client.get(reverse("class_join", args=[self.classroom.invite_code]))
        self.assertContains(self.client.get(reverse("exam_list")), "آزمون کلاسی")
        response = self.client.post(reverse("start_exam", args=[self.exam.pk]))
        attempt = Attempt.objects.get(student=outsider, exam=self.exam)
        self.assertRedirects(response, reverse("take_exam", args=[attempt.pk]))

    def test_exam_without_classroom_is_not_visible_to_students(self):
        orphan = Exam.objects.create(
            title="آزمون بدون کلاس", subject="شبکه", is_published=True,
            created_by=self.teacher,
        )
        Question.objects.create(
            exam=orphan, text="سؤال؟", option_a="الف", option_b="ب",
            option_c="ج", option_d="د", correct_option="A",
        )
        student = User.objects.create_user("solo", password="test-pass-123")
        Profile.objects.create(user=student, role=Profile.Role.STUDENT, student_number="2")
        Enrollment.objects.create(classroom=self.classroom, student=student)
        self.client.force_login(student)
        self.assertNotContains(self.client.get(reverse("exam_list")), "آزمون بدون کلاس")
        response = self.client.post(reverse("start_exam", args=[orphan.pk]))
        self.assertRedirects(response, reverse("exam_list"))

    def _enrolled_student(self, username):
        student = User.objects.create_user(username, password="test-pass-123")
        Profile.objects.create(user=student, role=Profile.Role.STUDENT, student_number="3")
        Enrollment.objects.create(classroom=self.classroom, student=student)
        return student

    def test_answer_change_wrong_to_right_grades_correctly(self):
        student = self._enrolled_student("changer1")
        attempt = Attempt.objects.create(exam=self.exam, student=student)
        Answer.objects.create(attempt=attempt, question=self.q1, selected_option="A")
        Answer.objects.update_or_create(
            attempt=attempt, question=self.q1, defaults={"selected_option": "B"}
        )
        self.assertTrue(Answer.objects.get(attempt=attempt, question=self.q1).is_correct)
        attempt.grade()
        self.assertEqual(attempt.score, 2)

    def test_answer_change_right_to_wrong_grades_correctly(self):
        student = self._enrolled_student("changer2")
        attempt = Attempt.objects.create(exam=self.exam, student=student)
        Answer.objects.create(attempt=attempt, question=self.q1, selected_option="B")
        Answer.objects.create(attempt=attempt, question=self.q2, selected_option="A")
        Answer.objects.update_or_create(
            attempt=attempt, question=self.q1, defaults={"selected_option": "A"}
        )
        self.assertFalse(Answer.objects.get(attempt=attempt, question=self.q1).is_correct)
        attempt.grade()
        self.assertEqual(attempt.score, 1)
        self.assertEqual(attempt.total_score, 3)

    def test_publish_zero_question_exam_is_blocked_in_form(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("teacher_exam_create"),
            {
                "title": "آزمون خالی", "subject": "شبکه", "description": "",
                "instructions": "", "duration_minutes": 10, "pass_percentage": 50,
                "is_published": "on", "classroom": self.classroom.pk,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Exam.objects.filter(title="آزمون خالی").exists())

    def test_question_edit_regrades_finished_attempts(self):
        student = self._enrolled_student("regraded")
        attempt = Attempt.objects.create(exam=self.exam, student=student)
        Answer.objects.create(attempt=attempt, question=self.q1, selected_option="B")
        attempt.grade()
        self.assertEqual(attempt.score, 2)
        submitted_at = attempt.submitted_at
        self.client.force_login(self.teacher)
        self.client.post(
            reverse("teacher_question_edit", args=[self.q1.pk]),
            {
                "text": self.q1.text, "option_a": "الف", "option_b": "ب",
                "option_c": "ج", "option_d": "د", "correct_option": "A",
                "explanation": "", "points": 2, "difficulty": "medium", "order": 1,
            },
        )
        attempt.refresh_from_db()
        self.assertEqual(attempt.score, 0)
        self.assertEqual(attempt.status, Attempt.Status.SUBMITTED)
        self.assertEqual(attempt.submitted_at, submitted_at)
