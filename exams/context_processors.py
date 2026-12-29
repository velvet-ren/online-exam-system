from .models import Profile


def user_role(request):
    """Expose the signed-in user's role so the nav can hide role-specific items."""
    if not request.user.is_authenticated:
        return {"is_teacher_user": False, "is_student_user": False}
    profile, _ = Profile.objects.get_or_create(user=request.user)
    return {
        "is_teacher_user": profile.is_teacher,
        "is_student_user": profile.is_student,
    }
