# سامانه آزمون آنلاین

یک سامانه دانشگاهی کامل برای برگزاری آزمون آنلاین با **Python و Django** در بک‌اند و **HTML، CSS و JavaScript** در فرانت‌اند.

> ساخته‌شده توسط **Kashira**  
> Telegram: [@vmware_com](https://t.me/vmware_com)

## امکانات

### دانشجو
- ثبت‌نام و ورود با نقش دانشجو
- داشبورد شخصی و مشاهده آزمون‌های فعال
- جست‌وجو و فیلتر آزمون‌ها بر اساس درس
- شرکت در آزمون با تایمر دقیق سمت سرور
- ذخیره خودکار پاسخ‌ها با AJAX و امکان ادامه آزمون نیمه‌کاره
- ثبت خودکار هنگام تمام‌شدن زمان
- نمره‌دهی فوری، درصد، وضعیت قبولی و مرور پاسخ‌ها همراه با توضیح
- تاریخچه نتایج و چاپ کارنامه

### استاد
- داشبورد مدیریت آزمون‌ها
- ساخت، ویرایش، حذف و انتشار آزمون
- زمان‌بندی شروع و پایان آزمون
- افزودن و ویرایش سؤال چهارگزینه‌ای با نمره، سطح دشواری و توضیح پاسخ
- ترتیب تصادفی سؤال‌ها برای هر دانشجو
- مشاهده رتبه‌بندی دانشجویان و آمار قبولی
- تحلیل درصد پاسخ درست هر سؤال
- خروجی CSV نتایج

### فنی
- رابط فارسی و راست‌چین، تمیز، مینیمال و واکنش‌گرا
- پاسخ درست سؤال‌ها تا قبل از ثبت نهایی به مرورگر ارسال نمی‌شود
- کنترل دسترسی بر اساس نقش و مالکیت آزمون/نتیجه
- پنل مدیریت Django
- داده نمونه آماده برای ارائه و تست
- تست‌های خودکار برای جریان اصلی آزمون، امنیت دسترسی، اتمام زمان و گزارش‌گیری
- GitHub Actions برای اجرای تست‌ها
- Dockerfile برای اجرای کانتینری

## تکنولوژی‌ها

- Python 3.12
- Django 5.2
- SQLite
- HTML5
- CSS3
- JavaScript (Vanilla)

## اجرا روی سیستم شخصی

```bash
git clone https://github.com/velvet-ren/online-exam-system.git
cd online-exam-system

python -m venv .venv
```

فعال‌سازی محیط مجازی در Windows:

```powershell
.venv\Scripts\activate
```

فعال‌سازی در Linux/macOS:

```bash
source .venv/bin/activate
```

نصب وابستگی‌ها و آماده‌سازی دیتابیس:

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

سپس مرورگر را باز کنید:

```text
http://127.0.0.1:8000/
```

## حساب‌های نمونه

| نقش | نام کاربری | رمز عبور |
|---|---|---|
| استاد | `teacher` | `teacher123` |
| دانشجو | `student` | `student123` |

دستور `seed_demo` سه آزمون نمونه در موضوع‌های برنامه‌نویسی پایتون، پایگاه داده و شبکه می‌سازد.

## ساخت مدیر سیستم

```bash
python manage.py createsuperuser
```

پنل مدیریت در مسیر زیر در دسترس است:

```text
http://127.0.0.1:8000/admin/
```

## اجرای تست‌ها

```bash
python manage.py test
```

## اجرا با Docker

```bash
docker build -t online-exam-system .
docker run --rm -p 8000:8000 online-exam-system
```

## ساختار پروژه

```text
online-exam-system/
├── config/                  # تنظیمات اصلی Django
├── exams/
│   ├── management/commands/ # دستور ساخت داده نمونه
│   ├── migrations/
│   ├── admin.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── static/
│   ├── css/style.css
│   └── js/
│       ├── main.js
│       └── exam.js
├── templates/
│   ├── exams/
│   └── registration/
├── Dockerfile
├── manage.py
└── requirements.txt
```

## مدل داده

- `Profile`: نقش دانشجو/استاد و اطلاعات دانشگاهی
- `Exam`: اطلاعات، زمان‌بندی و تنظیمات آزمون
- `Question`: سؤال چهارگزینه‌ای، پاسخ درست، نمره و توضیح
- `Attempt`: شرکت هر دانشجو، وضعیت، زمان و نتیجه
- `Answer`: پاسخ انتخاب‌شده و وضعیت درستی آن

## تنظیمات محیطی

برای اجرای واقعی، متغیرهای زیر را تنظیم کنید:

```env
DJANGO_SECRET_KEY=یک-کلید-امن
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=example.com,www.example.com
```

نمونه تنظیمات در فایل `.env.example` قرار دارد.

## مجوز

MIT License — Kashira
