from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import ClassRoom, Exam, Profile, Question


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = (css + " form-control").strip()


class RegisterForm(StyledFormMixin, UserCreationForm):
    first_name = forms.CharField(label="نام", max_length=60, required=False)
    last_name = forms.CharField(label="نام خانوادگی", max_length=60, required=False)
    email = forms.EmailField(label="ایمیل", required=False)
    role = forms.ChoiceField(label="نقش", choices=Profile.Role.choices)
    student_number = forms.CharField(label="شماره دانشجویی", max_length=30, required=False)
    field_of_study = forms.CharField(label="رشته تحصیلی", max_length=100, required=False)

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "نام کاربری"
        self.fields["password1"].label = "رمز عبور"
        self.fields["password2"].label = "تکرار رمز عبور"
        self.fields["username"].help_text = "فقط حروف انگلیسی، عدد و نشانه‌های . _ - + @"
        self.fields["password1"].help_text = "حداقل ۸ کاراکتر و نه خیلی ساده."
        self.fields["password2"].help_text = ""

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        if role == Profile.Role.TEACHER:
            # Student number is only for students; ignore whatever was sent.
            cleaned["student_number"] = ""
        elif role == Profile.Role.STUDENT and not cleaned.get("student_number"):
            self.add_error("student_number", "شماره دانشجویی برای دانشجو الزامی است.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
            Profile.objects.create(
                user=user,
                role=self.cleaned_data["role"],
                student_number=self.cleaned_data["student_number"],
                field_of_study=self.cleaned_data["field_of_study"],
            )
        return user


class ProfileForm(StyledFormMixin, forms.ModelForm):
    first_name = forms.CharField(label="نام", max_length=60, required=False)
    last_name = forms.CharField(label="نام خانوادگی", max_length=60, required=False)
    email = forms.EmailField(label="ایمیل", required=False)

    class Meta:
        model = Profile
        fields = ["student_number", "field_of_study"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.is_teacher:
            # Teachers have no student number.
            self.fields.pop("student_number", None)
        if self.instance and self.instance.user_id:
            self.fields["first_name"].initial = self.instance.user.first_name
            self.fields["last_name"].initial = self.instance.user.last_name
            self.fields["email"].initial = self.instance.user.email

    def save(self, commit=True):
        profile = super().save(commit=False)
        if profile.is_teacher:
            profile.student_number = ""
        profile.user.first_name = self.cleaned_data["first_name"]
        profile.user.last_name = self.cleaned_data["last_name"]
        profile.user.email = self.cleaned_data["email"]
        if commit:
            profile.user.save(update_fields=["first_name", "last_name", "email"])
            profile.save()
        return profile


class ExamForm(StyledFormMixin, forms.ModelForm):
    starts_at = forms.DateTimeField(
        label="زمان شروع (اختیاری)",
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        input_formats=["%Y-%m-%dT%H:%M"],
    )
    ends_at = forms.DateTimeField(
        label="زمان پایان (اختیاری)",
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    class Meta:
        model = Exam
        fields = [
            "title",
            "subject",
            "description",
            "instructions",
            "duration_minutes",
            "pass_percentage",
            "starts_at",
            "ends_at",
            "shuffle_questions",
            "show_answers_after_submit",
            "is_published",
            "classroom",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "instructions": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # A teacher can only attach an exam to one of their own classes.
        if user is not None and not user.is_staff:
            self.fields["classroom"].queryset = ClassRoom.objects.filter(teacher=user)
        self.fields["classroom"].empty_label = "بدون کلاس (فقط پیش‌نمایش استاد)"

    def clean(self):
        cleaned = super().clean()
        starts_at = cleaned.get("starts_at")
        ends_at = cleaned.get("ends_at")
        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error("ends_at", "زمان پایان باید بعد از زمان شروع باشد.")
        if cleaned.get("is_published"):
            question_count = self.instance.question_count if self.instance.pk else 0
            if question_count == 0:
                self.add_error(
                    "is_published",
                    "آزمون بدون سؤال قابل انتشار نیست؛ ابتدا حداقل یک سؤال اضافه کنید.",
                )
        return cleaned


class ClassRoomForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ClassRoom
        fields = ["name", "subject", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class QuestionForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Question
        fields = [
            "text",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "correct_option",
            "explanation",
            "points",
            "difficulty",
            "order",
        ]
        widgets = {
            "text": forms.Textarea(attrs={"rows": 3}),
            "explanation": forms.Textarea(attrs={"rows": 2}),
        }
