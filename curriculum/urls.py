from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("plans/", views.plan_list, name="plan_list"),
    path("plans/new/", views.plan_create, name="plan_create"),
    path("plans/<int:pk>/", views.plan_detail, name="plan_detail"),
    path("plans/<int:pk>/edit/", views.plan_edit, name="plan_edit"),
    path("plans/<int:pk>/submit/", views.plan_submit, name="plan_submit"),
    path("plans/<int:pk>/approve/", views.plan_approve, name="plan_approve"),
    path("plans/<int:pk>/reject/", views.plan_reject, name="plan_reject"),
    path("plans/<int:pk>/pdf/", views.plan_pdf, name="plan_pdf"),
    path("exports/plans.xlsx", views.export_plans_excel, name="export_plans_excel"),
    path("imports/courses/", views.import_courses, name="import_courses"),
    path("batch/policy-clause/", views.batch_policy_clause, name="batch_policy_clause"),
]
