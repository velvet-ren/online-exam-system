from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "مدیریت سامانه آزمون آنلاین"
admin.site.site_title = "سامانه آزمون آنلاین"
admin.site.index_title = "پنل مدیریت"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("exams.urls")),
]
