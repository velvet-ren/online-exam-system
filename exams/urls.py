from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("login/", views.ExamLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("profile/", views.profile_edit, name="profile"),
    path("exams/", views.exam_list, name="exam_list"),
    path("exams/<int:pk>/", views.exam_detail, name="exam_detail"),
    path("exams/<int:pk>/start/", views.start_exam, name="start_exam"),
    path("attempts/<int:attempt_id>/take/", views.take_exam, name="take_exam"),
    path("attempts/<int:attempt_id>/autosave/", views.autosave_answer, name="autosave_answer"),
    path("attempts/<int:attempt_id>/submit/", views.submit_exam, name="submit_exam"),
    path("attempts/<int:attempt_id>/result/", views.attempt_result, name="attempt_result"),
    path("my-results/", views.my_results, name="my_results"),
    # Classes
    path("classes/", views.class_list, name="class_list"),
    path("classes/new/", views.class_create, name="class_create"),
    path("classes/<int:pk>/", views.class_detail, name="class_detail"),
    path(
        "classes/<int:pk>/students/<int:enrollment_id>/remove/",
        views.class_remove_student,
        name="class_remove_student",
    ),
    path("classes/join/<str:code>/", views.class_join, name="class_join"),
    # Teacher
    path("teacher/exams/new/", views.teacher_exam_create, name="teacher_exam_create"),
    path("teacher/exams/<int:pk>/", views.teacher_exam_manage, name="teacher_exam_manage"),
    path("teacher/exams/<int:pk>/edit/", views.teacher_exam_edit, name="teacher_exam_edit"),
    path("teacher/exams/<int:pk>/delete/", views.teacher_exam_delete, name="teacher_exam_delete"),
    path(
        "teacher/exams/<int:pk>/toggle-publish/",
        views.teacher_exam_toggle_publish,
        name="teacher_exam_toggle_publish",
    ),
    path(
        "teacher/exams/<int:exam_pk>/questions/new/",
        views.teacher_question_create,
        name="teacher_question_create",
    ),
    path(
        "teacher/questions/<int:pk>/edit/",
        views.teacher_question_edit,
        name="teacher_question_edit",
    ),
    path(
        "teacher/questions/<int:pk>/delete/",
        views.teacher_question_delete,
        name="teacher_question_delete",
    ),
    path(
        "teacher/exams/<int:pk>/results/",
        views.teacher_exam_results,
        name="teacher_exam_results",
    ),
    path(
        "teacher/exams/<int:pk>/results.csv",
        views.teacher_exam_export_csv,
        name="teacher_exam_export_csv",
    ),
]
