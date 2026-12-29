import csv
import json
import random
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ExamForm, ProfileForm, QuestionForm, RegisterForm
from .models import Answer, Attempt, Exam, Profile, Question


def get_profile(user):
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile


def ordered_questions(attempt):
    """Questions in the order this student sees them.

    The shuffle is seeded by the attempt id, so the exam page and the
    result review always agree on the order without storing it.
    """
    questions = list(attempt.exam.questions.all())
    if attempt.exam.shuffle_questions:
        random.Random(attempt.pk * 7919).shuffle(questions)
    return questions


def teacher_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not get_profile(request.user).is_teacher:
            messages.error(request, "این بخش فقط برای استادان است.")
            return redirect("dashboard")
        return view_func(request, *args, **kwargs)

    return wrapper


class ExamLoginView(LoginView):
    template_name = "registration/login.html"

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["username"].label = "نام کاربری"
        form.fields["password"].label = "رمز عبور"
        for field in form.fields.values():
            field.widget.attrs["class"] = "form-control"
        return form


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "حساب شما ساخته شد. خوش آمدید.")
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


def home(request):
    exams = (
        Exam.objects.filter(is_published=True)
        .select_related("created_by")
        .prefetch_related("questions")
        .order_by("-created_at")[:6]
    )
    stats = {
        "exams": Exam.objects.filter(is_published=True).count(),
        "questions": Question.objects.filter(exam__is_published=True).count(),
        "attempts": Attempt.objects.exclude(status=Attempt.Status.IN_PROGRESS).count(),
        "students": Profile.objects.filter(role=Profile.Role.STUDENT).count(),
    }
    return render(request, "exams/home.html", {"exams": exams, "stats": stats})


@login_required
def dashboard(request):
    profile = get_profile(request.user)
    if profile.is_teacher:
        exams = (
            Exam.objects.filter(created_by=request.user)
            .annotate(
                attempts_count=Count("attempts", distinct=True),
                questions_count=Count("questions", distinct=True),
            )
            .order_by("-created_at")
        )
        finished = Attempt.objects.filter(
            exam__created_by=request.user
        ).exclude(status=Attempt.Status.IN_PROGRESS)
        context = {
            "profile": profile,
            "exams": exams[:8],
            "exam_count": exams.count(),
            "attempt_count": finished.count(),
            "average": finished.aggregate(value=Avg("percentage"))["value"] or 0,
            "recent_attempts": finished.select_related("student", "exam")[:8],
        }
        return render(request, "exams/teacher_dashboard.html", context)

    attempts = Attempt.objects.filter(student=request.user).select_related("exam")
    finished = attempts.exclude(status=Attempt.Status.IN_PROGRESS)
    available = (
        Exam.objects.filter(is_published=True)
        .select_related("created_by")
        .prefetch_related("questions")
        .order_by("-created_at")
    )
    context = {
        "profile": profile,
        "available_exams": [exam for exam in available if exam.is_open][:6],
        "in_progress": attempts.filter(status=Attempt.Status.IN_PROGRESS).first(),
        "finished_count": finished.count(),
        "average": finished.aggregate(value=Avg("percentage"))["value"] or 0,
        "passed_count": finished.filter(passed=True).count(),
        "recent_attempts": finished[:6],
    }
    return render(request, "exams/student_dashboard.html", context)


@login_required
def profile_edit(request):
    profile = get_profile(request.user)
    form = ProfileForm(request.POST or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "پروفایل شما به‌روز شد.")
        return redirect("dashboard")
    return render(request, "exams/profile.html", {"form": form, "profile": profile})


def exam_list(request):
    query = request.GET.get("q", "").strip()
    subject = request.GET.get("subject", "").strip()
    exams = (
        Exam.objects.filter(is_published=True)
        .select_related("created_by")
        .prefetch_related("questions")
        .order_by("-created_at")
    )
    if query:
        exams = exams.filter(
            Q(title__icontains=query)
            | Q(subject__icontains=query)
            | Q(description__icontains=query)
        )
    if subject:
        exams = exams.filter(subject=subject)
    subjects = (
        Exam.objects.filter(is_published=True)
        .values_list("subject", flat=True)
        .distinct()
        .order_by("subject")
    )
    page = Paginator(exams, 9).get_page(request.GET.get("page"))
    return render(
        request,
        "exams/exam_list.html",
        {"page": page, "query": query, "subject": subject, "subjects": subjects},
    )


def exam_detail(request, pk):
    exam = get_object_or_404(
        Exam.objects.select_related("created_by").prefetch_related("questions"), pk=pk
    )
    is_owner = request.user.is_authenticated and exam.created_by_id == request.user.id
    if not exam.is_published and not is_owner and not request.user.is_staff:
        messages.error(request, "این آزمون هنوز منتشر نشده است.")
        return redirect("exam_list")
    my_attempts = []
    active_attempt = None
    if request.user.is_authenticated:
        my_attempts = Attempt.objects.filter(exam=exam, student=request.user)
        active_attempt = my_attempts.filter(status=Attempt.Status.IN_PROGRESS).first()
    return render(
        request,
        "exams/exam_detail.html",
        {
            "exam": exam,
            "my_attempts": my_attempts[:5],
            "active_attempt": active_attempt,
            "is_owner": is_owner,
        },
    )


@login_required
@require_POST
def start_exam(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    if get_profile(request.user).is_teacher and not request.user.is_staff:
        messages.info(request, "برای پیش‌نمایش آزمون از بخش مدیریت آزمون استفاده کنید.")
        return redirect("teacher_exam_manage", pk=exam.pk)
    if not exam.is_open:
        messages.error(request, "این آزمون در حال حاضر فعال نیست.")
        return redirect("exam_detail", pk=exam.pk)
    attempt, _ = Attempt.objects.get_or_create(
        exam=exam,
        student=request.user,
        status=Attempt.Status.IN_PROGRESS,
    )
    return redirect("take_exam", attempt_id=attempt.pk)


@login_required
def take_exam(request, attempt_id):
    attempt = get_object_or_404(
        Attempt.objects.select_related("exam", "student"), pk=attempt_id, student=request.user
    )
    if attempt.is_finished:
        return redirect("attempt_result", attempt_id=attempt.pk)
    if attempt.remaining_seconds <= 0:
        attempt.grade(expired=True)
        messages.warning(request, "زمان آزمون تمام شد و پاسخ‌های ذخیره‌شده ثبت شدند.")
        return redirect("attempt_result", attempt_id=attempt.pk)

    questions = ordered_questions(attempt)
    saved = {
        answer.question_id: answer.selected_option
        for answer in attempt.answers.all()
    }
    for question in questions:
        question.saved_option = saved.get(question.id, "")
    return render(
        request,
        "exams/take_exam.html",
        {
            "attempt": attempt,
            "exam": attempt.exam,
            "questions": questions,
            "answered_count": len([value for value in saved.values() if value]),
        },
    )


@login_required
@require_POST
def autosave_answer(request, attempt_id):
    attempt = get_object_or_404(Attempt, pk=attempt_id, student=request.user)
    if attempt.is_finished:
        return JsonResponse({"ok": False, "error": "finished"}, status=409)
    if attempt.remaining_seconds <= 0:
        attempt.grade(expired=True)
        return JsonResponse({"ok": False, "error": "expired"}, status=409)
    try:
        payload = json.loads(request.body.decode("utf-8"))
        question_id = int(payload["question_id"])
        selected = str(payload["selected_option"]).upper()
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return JsonResponse({"ok": False, "error": "invalid"}, status=400)
    if selected not in {"A", "B", "C", "D", ""}:
        return JsonResponse({"ok": False, "error": "invalid_option"}, status=400)
    question = get_object_or_404(Question, pk=question_id, exam=attempt.exam)
    Answer.objects.update_or_create(
        attempt=attempt,
        question=question,
        defaults={"selected_option": selected},
    )
    answered = attempt.answers.exclude(selected_option="").count()
    return JsonResponse(
        {"ok": True, "answered": answered, "remaining_seconds": attempt.remaining_seconds}
    )


@login_required
@require_POST
def submit_exam(request, attempt_id):
    attempt = get_object_or_404(Attempt, pk=attempt_id, student=request.user)
    if attempt.is_finished:
        return redirect("attempt_result", attempt_id=attempt.pk)
    expired = attempt.remaining_seconds <= 0
    if not expired:
        for question in attempt.exam.questions.all():
            selected = request.POST.get(f"question_{question.id}", "").upper()
            if selected in {"A", "B", "C", "D"}:
                Answer.objects.update_or_create(
                    attempt=attempt,
                    question=question,
                    defaults={"selected_option": selected},
                )
    attempt.grade(expired=expired)
    messages.success(request, "آزمون شما ثبت و نمره‌دهی شد.")
    return redirect("attempt_result", attempt_id=attempt.pk)


@login_required
def attempt_result(request, attempt_id):
    attempt = get_object_or_404(
        Attempt.objects.select_related("exam", "student"), pk=attempt_id
    )
    is_owner = attempt.student_id == request.user.id
    is_teacher = attempt.exam.created_by_id == request.user.id or request.user.is_staff
    if not (is_owner or is_teacher):
        messages.error(request, "دسترسی به این نتیجه مجاز نیست.")
        return redirect("dashboard")
    if not attempt.is_finished:
        return redirect("take_exam", attempt_id=attempt.pk)
    answers = {
        answer.question_id: answer
        for answer in attempt.answers.select_related("question")
    }
    review = []
    for question in ordered_questions(attempt):
        answer = answers.get(question.id)
        review.append({"question": question, "answer": answer})
    correct_count = sum(1 for item in review if item["answer"] and item["answer"].is_correct)
    return render(
        request,
        "exams/result.html",
        {
            "attempt": attempt,
            "exam": attempt.exam,
            "review": review,
            "correct_count": correct_count,
            "show_answers": attempt.exam.show_answers_after_submit or is_teacher,
        },
    )


@login_required
def my_results(request):
    attempts = (
        Attempt.objects.filter(student=request.user)
        .exclude(status=Attempt.Status.IN_PROGRESS)
        .select_related("exam")
    )
    page = Paginator(attempts, 10).get_page(request.GET.get("page"))
    return render(request, "exams/my_results.html", {"page": page})


# ---------- Teacher area ----------


@teacher_required
def teacher_exam_create(request):
    form = ExamForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        exam = form.save(commit=False)
        exam.created_by = request.user
        exam.save()
        messages.success(request, "آزمون ساخته شد. حالا سؤال‌ها را اضافه کنید.")
        return redirect("teacher_exam_manage", pk=exam.pk)
    return render(request, "exams/exam_form.html", {"form": form, "title": "ساخت آزمون جدید"})


@teacher_required
def teacher_exam_edit(request, pk):
    exam = get_object_or_404(Exam, pk=pk, created_by=request.user)
    form = ExamForm(request.POST or None, instance=exam)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تغییرات آزمون ذخیره شد.")
        return redirect("teacher_exam_manage", pk=exam.pk)
    return render(request, "exams/exam_form.html", {"form": form, "title": "ویرایش آزمون", "exam": exam})


@teacher_required
@require_POST
def teacher_exam_delete(request, pk):
    exam = get_object_or_404(Exam, pk=pk, created_by=request.user)
    exam.delete()
    messages.success(request, "آزمون حذف شد.")
    return redirect("dashboard")


@teacher_required
@require_POST
def teacher_exam_toggle_publish(request, pk):
    exam = get_object_or_404(Exam, pk=pk, created_by=request.user)
    if not exam.is_published and exam.question_count == 0:
        messages.error(request, "برای انتشار، ابتدا حداقل یک سؤال اضافه کنید.")
    else:
        exam.is_published = not exam.is_published
        exam.save(update_fields=["is_published", "updated_at"])
        messages.success(
            request, "آزمون منتشر شد." if exam.is_published else "آزمون از انتشار خارج شد."
        )
    return redirect("teacher_exam_manage", pk=exam.pk)


@teacher_required
def teacher_exam_manage(request, pk):
    exam = get_object_or_404(Exam, pk=pk, created_by=request.user)
    questions = exam.questions.all()
    attempts = exam.attempts.exclude(status=Attempt.Status.IN_PROGRESS)
    return render(
        request,
        "exams/teacher_exam_manage.html",
        {
            "exam": exam,
            "questions": questions,
            "attempt_count": attempts.count(),
            "average": attempts.aggregate(value=Avg("percentage"))["value"] or 0,
        },
    )


@teacher_required
def teacher_question_create(request, exam_pk):
    exam = get_object_or_404(Exam, pk=exam_pk, created_by=request.user)
    initial = {"order": exam.question_count + 1}
    form = QuestionForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        question = form.save(commit=False)
        question.exam = exam
        question.save()
        messages.success(request, "سؤال اضافه شد.")
        if request.POST.get("save_and_add"):
            return redirect("teacher_question_create", exam_pk=exam.pk)
        return redirect("teacher_exam_manage", pk=exam.pk)
    return render(
        request,
        "exams/question_form.html",
        {"form": form, "exam": exam, "title": "افزودن سؤال"},
    )


@teacher_required
def teacher_question_edit(request, pk):
    question = get_object_or_404(Question, pk=pk, exam__created_by=request.user)
    form = QuestionForm(request.POST or None, instance=question)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "سؤال به‌روز شد.")
        return redirect("teacher_exam_manage", pk=question.exam.pk)
    return render(
        request,
        "exams/question_form.html",
        {"form": form, "exam": question.exam, "title": "ویرایش سؤال"},
    )


@teacher_required
@require_POST
def teacher_question_delete(request, pk):
    question = get_object_or_404(Question, pk=pk, exam__created_by=request.user)
    exam_pk = question.exam.pk
    question.delete()
    messages.success(request, "سؤال حذف شد.")
    return redirect("teacher_exam_manage", pk=exam_pk)


@teacher_required
def teacher_exam_results(request, pk):
    exam = get_object_or_404(Exam, pk=pk, created_by=request.user)
    attempts = (
        exam.attempts.exclude(status=Attempt.Status.IN_PROGRESS)
        .select_related("student")
        .order_by("-percentage", "-submitted_at")
    )
    total = attempts.count()
    passed = attempts.filter(passed=True).count()
    question_stats = []
    for question in exam.questions.all():
        answers = Answer.objects.filter(
            question=question, attempt__status__in=["submitted", "expired"]
        )
        answered = answers.exclude(selected_option="").count()
        correct = answers.filter(is_correct=True).count()
        question_stats.append(
            {
                "question": question,
                "answered": answered,
                "correct": correct,
                "rate": round((correct / answered) * 100) if answered else 0,
            }
        )
    context = {
        "exam": exam,
        "attempts": attempts,
        "total": total,
        "passed": passed,
        "pass_rate": round((passed / total) * 100) if total else 0,
        "average": attempts.aggregate(value=Avg("percentage"))["value"] or 0,
        "question_stats": question_stats,
    }
    return render(request, "exams/teacher_results.html", context)


@teacher_required
def teacher_exam_export_csv(request, pk):
    exam = get_object_or_404(Exam, pk=pk, created_by=request.user)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="exam-{exam.pk}-results.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(["نام کاربری", "نام دانشجو", "نمره", "نمره کل", "درصد", "وضعیت", "زمان ثبت"])
    attempts = (
        exam.attempts.exclude(status=Attempt.Status.IN_PROGRESS)
        .select_related("student")
        .order_by("-percentage")
    )
    for attempt in attempts:
        writer.writerow(
            [
                attempt.student.username,
                attempt.student.get_full_name(),
                attempt.score,
                attempt.total_score,
                attempt.percentage,
                "قبول" if attempt.passed else "مردود",
                timezone.localtime(attempt.submitted_at).strftime("%Y-%m-%d %H:%M")
                if attempt.submitted_at
                else "",
            ]
        )
    return response
