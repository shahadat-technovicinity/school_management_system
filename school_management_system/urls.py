"""
URL configuration for school_management_system project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
# from django.contrib import admin
# from django.urls import path

# urlpatterns = [
#     path('admin/', admin.site.urls),
# ]

from django.contrib import admin
from django.urls import path, include
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from django.conf import settings
from django.conf.urls.static import static

schema_view = get_schema_view(
    openapi.Info(
        title="School Management System API",
        default_version="v1",
        description="API documentation for School Management System",
        terms_of_service="https://www.example.com/terms/",
        contact=openapi.Contact(email="support@example.com"),
        license=openapi.License(name="BSD License"),
    ),
    public=True,  # important
    permission_classes=(permissions.AllowAny,),  # no login required
)



urlpatterns = [
    # path("admin/", admin.site.urls),
    # your app APIs
    path("blog/", include("blog.urls")),

    path("overview/", include("Overview.urls")),

    ######### Mehedi##########
    path("auth/", include("userauthentication.urls")),
    path("auth-roles-permissions/", include("user_auth_roles_permissions.urls")),

    #####addmission
    # path("stdadmission/", include("student_admission.urls")), # Removed during refactor
    path("admissionexam/", include("admission_exam.urls")),
    path("admission_mm_window/", include("admission_mm_window.urls")),

    ## Academic Management
    path("academic_class_routine/", include("academic_class_routine.urls")),
    path("academic_online_class/", include("academic_online_class.urls")),
    path("academic_create_subject/", include("academic_create_subject.urls")),
    path("academic_mm_class_and_section/", include("academic_mm_class_and_section.urls")),


    ### Student Management
    #path("student_profile_create_all/", include("student_profile.urls")),
    path("student_mm_id_card/", include('student_mm_id_card.urls')),


    ######## Exam Management
    path("exam_management_exam_setup/", include("exam_mm_exam_setup.urls")),
    path("exam_mm_exmroutine_exmadmit/", include("exam_mm_exmroutine_exmadmit.urls")),
    path("exam_mm_question_bank/", include("exam_mm_question_bank.urls")),
    path("exam_mm_result_archive/", include("exam_mm_result_archive.urls")),
    path("exam_mm_seat_mm/", include("exam_mm_seat_mm.urls")),
    path("exam_mm_teacher_duty/", include("exam_mm_teacher_duty.urls")),
    

    ######## account Management
    path("account_mm_stipend_student/", include('account_mm_std_stipent.urls')),
    path("account_mm_income/", include('account_mm_income.urls')),
    path("account_mm_voucher_generate/", include('account_mm_voucher_generate.urls')),
    path("account_mm_create_fee/", include('account_mm_create_fee.urls')),
    path("account_mm_expence/", include('account_mm_expence.urls')),
    path("account_mm_collect_fee/", include('account_mm_collect_fee.urls')),
    path("accounts_mm_fee_type/", include('accounts_mm_fee_type.urls')),
    path("account_mm_bkash_payment/", include('account_mm_bkash_payment.urls')),



    

    ##### Teacher Management (Legacy)
    path("teacher_mmss_workdistribute/", include('teacher_mm_workdistribute.urls')),
    path("teacher_mmm_comitee/", include('teacher_mm_comitee.urls')),
    path("teacher_mmm_teacher/", include('teacher_mm_teacher.urls')),
    path("teacher_mm_former_teacher/", include('teacher_mm_former_teacher.urls')),
    path("teacher_mmm_teacher_leave/", include('teacher_mm_teacher_leave.urls')),
    path("teacher_mm_add_salary/", include('teacher_mm_add_salary.urls')),
    path("teacher_mm_votarlist/", include('teacher_mm_votarlist.urls')),




    ##### institute info Management
    path("institute_mm_institute_profile/", include('institute_mm_institute_profile.urls')),
    path("institute_mm_facilities/", include('institute_mm_facilities.urls')),
    path("institute_mm_academic_calender/", include('institute_mm_academic_calender.urls')),
    path("institute_mm_school_archive/", include('institute_mm_school_archive.urls')),


    ### Library Management
    path("library_mm_book_list/", include('library_mm_book_list.urls')),
    path("library_mm_book_distrubution/", include('library_mm_book_distrubution.urls')),
    path("library_mm_attendance/", include('library_mm_attendance.urls')),

    ### Event & student life management
    path("event_mm_picnic_mm/", include('event_mm_picnic_mm.urls')),
    path("event_mm_photo_gallery/", include('event_mm_photo_gallery.urls')),
    path("event_mm_teachers_diary/", include('event_mm_teachers_diary.urls')),
    path("event_mm_achivements/", include('event_mm_achivements.urls')),
    path("event_mm_training_mm/", include('event_mm_training_mm.urls')),
    path("event_mm_top_student/", include('event_mm_top_student.urls')),
    path("event_mm_magazine/", include('event_mm_magazine.urls')),


    ### Communication Center
    path("communication_center/", include('communication_center_general_notice.urls')),
    path("communication_canter_sms_template/", include('communication_canter_sms_template.urls')),
    path("communication_center_sentsms/", include('communication_center_sentsms.urls')),
    path("communication_center_sentemail/", include('communication_center_sentemail.urls')),





    ### Document management
    path("document_mm_document_storage/", include('document_mm_document_storage.urls')),
    path("document_mm_testimonial/", include('document_mm_testimonial.urls')),
    path("documment_mm_nothi/", include('documment_mm_nothi.urls')),
    path("document_mm_tcapplication/", include('document_mm_tcapplication.urls')),
    path("document_mm_caracter_certificate/", include('document_mm_caracter_certificate.urls')),
    path("document_mm_attestation_certificate/", include('document_mm_attestation_certificate.urls')),
    path("admission_mm_result_schedule/", include('admission_mm_result_schedule.urls')),
    path("visitor_mm_counter/", include('visitor_mm_counter.urls')),



    ### Report Centre
    path("report_centre_student_age/", include('report_centre_student_age.urls')),
    path("report_centre_attendance_report/", include('report_centre_attendance_report.urls')),
    path("report_centre_exam_reports/", include('report_centre_exam_reports.urls')),
    path("report_centre_visiting_report/", include('report_centre_visiting_report.urls')),
    path("report_centre_crime_report/", include('report_centre_crime_report.urls')),
    path("report_centre_ims/", include('report_centre_ims.urls')),
    path("report_centre_banbeis/", include('report_centre_banbeis.urls')),
    path("report_centre_feeandsalary/", include('report_centre_feeandsalary.urls')),

    





    ### home page
    path("homepage/", include('homepage.urls')),


    # path("academics/", include("apps.academics.urls")),
    # path("exams/", include("apps.exams.urls")),

    path("enrollments/", include("apps.enrollments.urls")),
    path("attendance/", include("apps.attendance.urls")),
    # path("id_cards/", include("apps.id_cards.urls")),
    path("admissions/", include("apps.admissions.urls")),
    path("students/", include("apps.students.urls")),
    path("documents/", include("apps.documents.urls")),
    # path("staff/", include('apps.staff.urls')),



    #### Registration management
    path("reg_mm_stock_event/", include('reg_mm_stock_event.urls')),


    # Swagger
    path("swagger/", schema_view.with_ui("swagger", cache_timeout=0), name="schema-swagger-ui"),
    path("redoc/", schema_view.with_ui("redoc", cache_timeout=0), name="schema-redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    from django.views.static import serve
    from django.urls import re_path
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]








# ===== শুধু বিকাশের জন্য আলাদা Swagger =====
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

bkash_schema_view = get_schema_view(
    openapi.Info(
        title="Harikhali High School - Education Fee API",
        default_version='v1',
        description="bKash Education Fee biller API: Due, Inquiry, Payment",
    ),
    public=True,
    permission_classes=[permissions.AllowAny],
    patterns=[path('account_mm_bkash_payment/', include('account_mm_bkash_payment.urls'))],
)

urlpatterns += [
    path('bkash-docs/', bkash_schema_view.with_ui('swagger', cache_timeout=0), name='bkash-docs'),
]