from django.urls import path

from . import programs, views

urlpatterns = [
    path("programs/", programs.index, name="programs"),
    path("programs/new/", programs.add, {"kind": "new"}, name="program_new"),
    path("programs/<int:pk>/", programs.detail, name="program"),
    path("programs/<int:pk>/import/", programs.ingest, name="program_import"),
    path("programs/<int:pk>/<str:kind>/", programs.add, name="program_add"),
    path("program-reports/<int:pk>/", programs.report, name="program_report"),
    path("program-reports/<int:pk>/finalize/", programs.finalize, name="program_finalize"),
    path("kpis/<int:pk>/edit/", views.kpi_edit, name="kpi_edit"),
    path(
        "results/<int:pk>/edit/", views.entry_edit, {"kind": "observation"}, name="observation_edit"
    ),
    path("expenses/<int:pk>/edit/", views.entry_edit, {"kind": "expense"}, name="expense_edit"),
    path("team/", views.team, name="team"),
    path("team/<int:pk>/remove/", views.member_remove, name="member_remove"),
    path("", views.dashboard, name="dashboard"),
    path("start/", views.onboard, name="onboard"),
    path("organization/switch/", views.switch_org, name="switch_org"),
    path("grants/", views.grant_list, name="grant_list"),
    path("grants/new/", views.grant_edit, name="grant_create"),
    path("grants/<int:pk>/", views.grant_detail, name="grant_detail"),
    path("grants/<int:pk>/edit/", views.grant_edit, name="grant_edit"),
    path("grants/<int:pk>/kpis/new/", views.grant_child, {"kind": "kpi"}, name="kpi_create"),
    path(
        "grants/<int:pk>/expenses/new/",
        views.grant_child,
        {"kind": "expense"},
        name="expense_create",
    ),
    path(
        "grants/<int:pk>/reports/new/", views.grant_child, {"kind": "report"}, name="report_create"
    ),
    path("kpis/<int:pk>/results/new/", views.observation_create, name="observation_create"),
    path("donors/", views.donor_list, name="donor_list"),
    path("donors/new/", views.donor_edit, name="donor_create"),
    path("donors/<int:pk>/edit/", views.donor_edit, name="donor_edit"),
    path("reports/", views.report_list, name="report_list"),
    path("reports/<int:pk>/", views.report_detail, name="report_detail"),
    path("reports/<int:pk>/edit/", views.report_edit, name="report_edit"),
    path("reports/<int:pk>/finalize/", views.report_finalize, name="report_finalize"),
    path("reports/<int:pk>/export/", views.report_csv, name="report_csv"),
]
