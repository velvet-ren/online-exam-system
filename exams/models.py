import secrets
from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Profile(models.Model):
    class Role(models.TextChoices):
        STUDENT = "student", "دانشجو"
        TEACHER = "teacher", "استاد"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    role = models.CharField("نقش", max_length=20, choices=Role.choices, default=Role.STUDENT)
    student_number = models.CharField("شماره دانشجویی", max_length=30, blank=True)
    field_of_study = models.CharField("رشته تحصیلی", max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "پروفایل کاربر"
        verbose_name_plural = "پروفایل کاربران"

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"

    @property
    def is_teacher(self):
        return self.role == self.Role.TEACHER or self.user.is_staff

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT and not self.user.is_staff


def generate_invite_code():
    return secrets.token_urlsafe(9)


class ClassRoom(models.Model):
    """A teacher's class; students join it through its invite link."""

    name = models.CharField("نام کلاس", max_length=200)
    subject = models.CharField("درس / موضوع", max_length=120, blank=True)
    description = models.TextField("توضیحات", blank=True)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="taught_classes",
        verbose_name="استاد",
    )
    invite_code = models.CharField(
        "کد دعوت", max_length=32, unique=True, default=generate_invite_code
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "کلاس"
        verbose_name_plural = "کلاس‌ها"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.invite_code:
            self.invite_code = generate_invite_code()
        while (
            ClassRoom.objects.filter(invite_code=self.invite_code)
            .exclude(pk=self.pk)
            .exists()
        ):
            self.invite_code = generate_invite_code()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("class_detail", kwargs={"pk": self.pk})

    def invite_path(self):
        return reverse("class_join", kwargs={"code": self.invite_code})

    @property
    def student_count(self):
        return self.enrollments.count()


class Enrollment(models.Model):
    classroom = models.ForeignKey(
        ClassRoom, on_delete=models.CASCADE, related_name="enrollments", verbose_name="کلاس"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name="دانشجو",
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["joined_at"]
        unique_together = ("classroom", "student")
        verbose_name = "عضویت در کلاس"
        verbose_name_plural = "عضویت‌های کلاس"

    def __str__(self):
        return f"{self.student.username} @ {self.classroom.name}"


class Exam(models.Model):
    title = models.CharField("عنوان آزمون", max_length=200)
    subject = models.CharField("درس / موضوع", max_length=120)
    description = models.TextField("توضیحات", blank=True)
    instructions = models.TextField(
        "راهنمای آزمون",
        blank=True,
        default="به همه سؤال‌ها پاسخ دهید. پاسخ‌ها به‌صورت خودکار ذخیره می‌شوند.",
    )
    duration_minutes = models.PositiveIntegerField(
        "مدت آزمون (دقیقه)",
        default=30,
        validators=[MinValueValidator(1), MaxValueValidator(600)],
    )
    pass_percentage = models.PositiveIntegerField(
        "حد نصاب قبولی (درصد)",
        default=50,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    starts_at = models.DateTimeField("زمان شروع", null=True, blank=True)
    ends_at = models.DateTimeField("زمان پایان", null=True, blank=True)
    shuffle_questions = models.BooleanField("ترتیب تصادفی سؤال‌ها", default=True)
    show_answers_after_submit = models.BooleanField(
        "نمایش پاسخ درست پس از ثبت", default=True
    )
    is_published = models.BooleanField("منتشر شده", default=False)
    classroom = models.ForeignKey(
        ClassRoom,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exams",
        verbose_name="کلاس",
        help_text="فقط دانشجویان عضو این کلاس می‌توانند در آزمون شرکت کنند.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_exams",
        verbose_name="سازنده",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "آزمون"
        verbose_name_plural = "آزمون‌ها"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("exam_detail", kwargs={"pk": self.pk})

    @property
    def question_count(self):
        return self.questions.count()

    @property
    def total_points(self):
        return sum(question.points for question in self.questions.all())

    @property
    def is_open(self):
        now = timezone.now()
        if not self.is_published or self.question_count == 0:
            return False
        if self.starts_at and now < self.starts_at:
            return False
        if self.ends_at and now > self.ends_at:
            return False
        return True

    @property
    def status_label(self):
        now = timezone.now()
        if not self.is_published:
            return "پیش‌نویس"
        if self.starts_at and now < self.starts_at:
            return "به‌زودی"
        if self.ends_at and now > self.ends_at:
            return "پایان‌یافته"
        return "فعال"


class Question(models.Model):
    class Difficulty(models.TextChoices):
        EASY = "easy", "آسان"
        MEDIUM = "medium", "متوسط"
        HARD = "hard", "سخت"

    class Option(models.TextChoices):
        A = "A", "گزینه ۱"
        B = "B", "گزینه ۲"
        C = "C", "گزینه ۳"
        D = "D", "گزینه ۴"

    exam = models.ForeignKey(
        Exam, on_delete=models.CASCADE, related_name="questions", verbose_name="آزمون"
    )
    text = models.TextField("متن سؤال")
    option_a = models.CharField("گزینه ۱", max_length=500)
    option_b = models.CharField("گزینه ۲", max_length=500)
    option_c = models.CharField("گزینه ۳", max_length=500)
    option_d = models.CharField("گزینه ۴", max_length=500)
    correct_option = models.CharField(
        "گزینه درست", max_length=1, choices=Option.choices, default=Option.A
    )
    explanation = models.TextField("توضیح پاسخ", blank=True)
    points = models.PositiveIntegerField(
        "نمره", default=1, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    difficulty = models.CharField(
        "سطح دشواری", max_length=10, choices=Difficulty.choices, default=Difficulty.MEDIUM
    )
    order = models.PositiveIntegerField("ترتیب", default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "سؤال"
        verbose_name_plural = "سؤال‌ها"

    def __str__(self):
        return self.text[:80]

    @property
    def options(self):
        return [
            ("A", self.option_a),
            ("B", self.option_b),
            ("C", self.option_c),
            ("D", self.option_d),
        ]

    def option_text(self, key):
        return dict(self.options).get(key, "")

    @property
    def correct_text(self):
        return self.option_text(self.correct_option)


class Attempt(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "در حال انجام"
        SUBMITTED = "submitted", "ثبت‌شده"
        EXPIRED = "expired", "پایان‌یافته با اتمام زمان"

    exam = models.ForeignKey(
        Exam, on_delete=models.CASCADE, related_name="attempts", verbose_name="آزمون"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="exam_attempts",
        verbose_name="دانشجو",
    )
    status = models.CharField(
        "وضعیت", max_length=20, choices=Status.choices, default=Status.IN_PROGRESS
    )
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.PositiveIntegerField("نمره کسب‌شده", default=0)
    total_score = models.PositiveIntegerField("نمره کل", default=0)
    percentage = models.FloatField("درصد", default=0)
    passed = models.BooleanField("قبول شده", default=False)

    class Meta:
        ordering = ["-started_at"]
        verbose_name = "شرکت در آزمون"
        verbose_name_plural = "شرکت‌ها در آزمون"

    def __str__(self):
        return f"{self.student.username} - {self.exam.title}"

    @property
    def deadline(self):
        return self.started_at + timedelta(minutes=self.exam.duration_minutes)

    @property
    def remaining_seconds(self):
        return max(0, int((self.deadline - timezone.now()).total_seconds()))

    @property
    def is_finished(self):
        return self.status != self.Status.IN_PROGRESS

    def grade(self, expired=False, preserve_submission=False):
        """Grade from the selected options directly.

        Correctness is computed against each question's current answer key
        (not the stored ``Answer.is_correct`` flag, which could be stale
        after an answer change), and the flag is re-persisted so review
        pages and statistics agree with the score.
        """
        answers = list(self.answers.select_related("question"))
        for answer in answers:
            answer.is_correct = bool(
                answer.selected_option
                and answer.selected_option == answer.question.correct_option
            )
        if answers:
            Answer.objects.bulk_update(answers, ["is_correct"])
        self.total_score = sum(q.points for q in self.exam.questions.all())
        self.score = sum(a.question.points for a in answers if a.is_correct)
        self.percentage = (
            round((self.score / self.total_score) * 100, 2) if self.total_score else 0
        )
        self.passed = self.percentage >= self.exam.pass_percentage
        if not preserve_submission:
            self.submitted_at = timezone.now()
            self.status = self.Status.EXPIRED if expired else self.Status.SUBMITTED
        self.save(
            update_fields=[
                "total_score",
                "score",
                "percentage",
                "passed",
                "submitted_at",
                "status",
            ]
        )
        return self

    def regrade(self):
        """Recompute a finished attempt's score, keeping status/submitted_at."""
        if self.is_finished:
            return self.grade(preserve_submission=True)
        return self


class Answer(models.Model):
    attempt = models.ForeignKey(
        Attempt, on_delete=models.CASCADE, related_name="answers", verbose_name="تلاش"
    )
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="answers", verbose_name="سؤال"
    )
    selected_option = models.CharField(
        "گزینه انتخاب‌شده",
        max_length=1,
        choices=Question.Option.choices,
        blank=True,
    )
    is_correct = models.BooleanField("درست است", default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("attempt", "question")
        verbose_name = "پاسخ"
        verbose_name_plural = "پاسخ‌ها"

    def __str__(self):
        return f"{self.attempt_id} / {self.question_id}: {self.selected_option or '-'}"

    def save(self, *args, **kwargs):
        self.is_correct = bool(
            self.selected_option and self.selected_option == self.question.correct_option
        )
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "selected_option" in update_fields:
            # update_or_create() in Django 5.2 saves only the changed fields;
            # make sure the recomputed correctness flag is persisted too.
            kwargs["update_fields"] = set(update_fields) | {"is_correct"}
        super().save(*args, **kwargs)
