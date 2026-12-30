import copy
import sys

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from exams.models import ClassRoom, Enrollment, Exam, Profile, Question


EXAMS = [
    {
        "title": "آزمون مبانی برنامه‌نویسی با پایتون",
        "subject": "برنامه‌نویسی",
        "description": "سنجش مفاهیم پایه پایتون، ساختارهای داده و کنترل جریان برنامه.",
        "duration_minutes": 20,
        "pass_percentage": 60,
        "questions": [
            ("خروجی print(2 ** 3) چیست؟", "5", "6", "8", "9", "C", "عملگر ** توان است و ۲ به توان ۳ برابر ۸ می‌شود."),
            ("کدام نوع داده در پایتون تغییرناپذیر است؟", "list", "dict", "set", "tuple", "D", "tuple پس از ساخته‌شدن قابل تغییر نیست."),
            ("برای تعریف تابع در پایتون از کدام کلمه استفاده می‌شود؟", "func", "def", "function", "lambda فقط", "B", "تابع با def تعریف می‌شود."),
            ("طول لیست [10, 20, 30] چقدر است؟", "2", "3", "30", "خطا", "B", "تابع len تعداد عضوها را برمی‌گرداند."),
            ("کدام گزینه یک دیکشنری معتبر است؟", "{1, 2}", "[1, 2]", "{'a': 1}", "(1, 2)", "C", "دیکشنری با کلید و مقدار تعریف می‌شود."),
            ("نتیجه عبارت 7 // 2 چیست؟", "3.5", "3", "4", "1", "B", "عملگر // تقسیم صحیح انجام می‌دهد."),
        ],
    },
    {
        "title": "آزمون پایگاه داده و SQL",
        "subject": "پایگاه داده",
        "description": "مفاهیم مدل رابطه‌ای، کلیدها و دستورهای اصلی SQL.",
        "duration_minutes": 25,
        "pass_percentage": 50,
        "questions": [
            ("کدام دستور برای خواندن داده از جدول استفاده می‌شود؟", "INSERT", "SELECT", "UPDATE", "DELETE", "B", "SELECT داده‌ها را بازیابی می‌کند."),
            ("کلید اصلی چه ویژگی‌ای دارد؟", "تکراری است", "می‌تواند خالی باشد", "یکتا و غیرخالی است", "فقط عددی است", "C", "کلید اصلی هر رکورد را به‌صورت یکتا مشخص می‌کند."),
            ("کدام بخش شرط رکوردها را در SELECT مشخص می‌کند؟", "WHERE", "ORDER", "GROUP", "JOIN", "A", "شرط فیلتر در WHERE نوشته می‌شود."),
            ("برای افزودن رکورد جدید از کدام دستور استفاده می‌شود؟", "CREATE", "ALTER", "INSERT INTO", "DROP", "C", "INSERT INTO رکورد جدید اضافه می‌کند."),
            ("کلید خارجی برای چیست؟", "حذف جدول", "ارتباط بین جدول‌ها", "رمزگذاری", "مرتب‌سازی", "B", "کلید خارجی ارتباط و یکپارچگی ارجاعی را حفظ می‌کند."),
            ("کدام دستور تعداد رکوردها را می‌شمارد؟", "SUM", "AVG", "COUNT", "MAX", "C", "COUNT تعداد رکوردها را برمی‌گرداند."),
        ],
    },
    {
        "title": "آزمون مبانی شبکه‌های کامپیوتری",
        "subject": "شبکه",
        "description": "مدل OSI، پروتکل‌های اصلی و مفاهیم پایه شبکه.",
        "duration_minutes": 20,
        "pass_percentage": 50,
        "questions": [
            ("پروتکل HTTP در کدام لایه مدل OSI قرار می‌گیرد؟", "فیزیکی", "شبکه", "کاربرد", "پیوند داده", "C", "HTTP پروتکل لایه کاربرد است."),
            ("وظیفه اصلی DNS چیست؟", "مسیریابی", "تبدیل نام دامنه به IP", "رمزگذاری", "فشرده‌سازی", "B", "DNS نام دامنه را به نشانی IP تبدیل می‌کند."),
            ("کدام پروتکل اتصال‌گرا و قابل اعتماد است؟", "UDP", "TCP", "ICMP", "ARP", "B", "TCP تحویل مطمئن و مرتب داده را تضمین می‌کند."),
            ("پورت پیش‌فرض HTTPS کدام است؟", "80", "21", "443", "25", "C", "HTTPS به‌صورت پیش‌فرض روی پورت 443 کار می‌کند."),
            ("آدرس IP نسخه ۴ چند بیت است؟", "16", "32", "64", "128", "B", "IPv4 از ۳۲ بیت تشکیل شده است."),
            ("دستگاه اصلی مسیریابی بین شبکه‌ها چیست؟", "هاب", "روتر", "تکرارکننده", "مودم فقط", "B", "روتر بسته‌ها را بین شبکه‌ها مسیریابی می‌کند."),
        ],
    },
]


class Command(BaseCommand):
    help = "ساخت کاربران و آزمون‌های نمونه برای نمایش سامانه"

    def handle(self, *args, **options):
        # Persian output must not crash on a Windows cp1252 console.
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        teacher, created = User.objects.get_or_create(
            username="teacher",
            defaults={"first_name": "استاد", "last_name": "نمونه", "email": "teacher@example.com"},
        )
        if created:
            teacher.set_password("teacher123")
            teacher.save()
        Profile.objects.update_or_create(
            user=teacher,
            defaults={"role": Profile.Role.TEACHER, "field_of_study": "مهندسی نرم‌افزار"},
        )

        student, created = User.objects.get_or_create(
            username="student",
            defaults={"first_name": "دانشجو", "last_name": "نمونه", "email": "student@example.com"},
        )
        if created:
            student.set_password("student123")
            student.save()
        Profile.objects.update_or_create(
            user=student,
            defaults={
                "role": Profile.Role.STUDENT,
                "student_number": "40110001",
                "field_of_study": "مهندسی نرم‌افزار",
            },
        )

        classroom, _ = ClassRoom.objects.get_or_create(
            teacher=teacher,
            name="کلاس نمونه مهندسی نرم‌افزار",
            defaults={"subject": "مهندسی نرم‌افزار", "description": "کلاس نمونه برای نمایش سامانه"},
        )
        Enrollment.objects.get_or_create(classroom=classroom, student=student)

        for raw_exam_data in EXAMS:
            exam_data = copy.deepcopy(raw_exam_data)
            questions = exam_data.pop("questions")
            exam, _ = Exam.objects.update_or_create(
                title=exam_data["title"],
                created_by=teacher,
                defaults={**exam_data, "is_published": True, "classroom": classroom},
            )
            for index, item in enumerate(questions, start=1):
                text, a, b, c, d, correct, explanation = item
                Question.objects.update_or_create(
                    exam=exam,
                    text=text,
                    defaults={
                        "option_a": a,
                        "option_b": b,
                        "option_c": c,
                        "option_d": d,
                        "correct_option": correct,
                        "explanation": explanation,
                        "points": 1,
                        "order": index,
                    },
                )

        self.stdout.write(self.style.SUCCESS("داده نمونه ساخته شد."))
        self.stdout.write("Teacher: teacher / teacher123")
        self.stdout.write("Student: student / student123")
        self.stdout.write(f"Demo class invite: {classroom.invite_path()} (code: {classroom.invite_code})")
