from django.contrib import admin

from .models import Answer, Attempt, ClassRoom, Enrollment, Exam, Profile, Question


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "role", "student_number", "field_of_study", "created_at"]
    list_filter = ["role", "field_of_study"]
    search_fields = ["user__username", "student_number"]


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1
    fields = ["text", "option_a", "option_b", "option_c", "option_d", "correct_option", "points", "order"]


class EnrollmentInline(admin.TabularInline):
    model = Enrollment
    extra = 0
    readonly_fields = ["joined_at"]


@admin.register(ClassRoom)
class ClassRoomAdmin(admin.ModelAdmin):
    list_display = ["name", "subject", "teacher", "invite_code", "created_at"]
    list_filter = ["subject"]
    search_fields = ["name", "subject", "invite_code"]
    inlines = [EnrollmentInline]


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ["title", "subject", "classroom", "created_by", "duration_minutes", "is_published", "created_at"]
    list_filter = ["is_published", "subject", "classroom"]
    search_fields = ["title", "subject", "description"]
    inlines = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ["text", "exam", "correct_option", "points", "difficulty"]
    list_filter = ["exam", "difficulty"]
    search_fields = ["text"]


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    readonly_fields = ["question", "selected_option", "is_correct"]


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ["student", "exam", "status", "score", "total_score", "percentage", "passed", "started_at"]
    list_filter = ["status", "passed", "exam"]
    search_fields = ["student__username", "exam__title"]
    inlines = [AnswerInline]
