from django.urls import path

from . import api

urlpatterns = [
    path("bootstrap/", api.bootstrap, name="api_bootstrap"),
    path("auth/login/", api.auth_login, name="api_login"),
    path("auth/register/", api.auth_register, name="api_register"),
    path("profile/", api.update_profile, name="api_profile"),
    path("profile/avatar/", api.update_avatar, name="api_profile_avatar"),
    path("avatars/<str:key>/", api.avatar, name="api_avatar"),
    path("auth/password/", api.change_password, name="api_change_password"),
    path("auth/logout/", api.auth_logout, name="api_logout"),
    path("lang/", api.set_lang, name="api_lang"),
    path("stages/", api.stages, name="api_stages"),
    path("stages/<slug:slug>/", api.stage_detail, name="api_stage_detail"),
    path("stages/<slug:slug>/start/", api.start_test, name="api_stage_start"),
    path("stages/<slug:slug>/retry/", api.retry_test, name="api_stage_retry"),
    path("stages/<slug:slug>/attempt/", api.current_attempt, name="api_stage_attempt"),
    path("stages/<slug:slug>/submit/", api.submit_test, name="api_stage_submit"),
    path("progress/", api.progress, name="api_progress"),
    path("exam-tickets/", api.exam_tickets, name="api_exam_tickets"),
    path("leaderboard/", api.leaderboard_view, name="api_leaderboard"),
    path("feedback/", api.feedback, name="api_feedback"),
    path("admin/feedback/", api.admin_feedback, name="api_admin_feedback"),
    path("admin/feedback/<int:feedback_id>/", api.admin_feedback_update, name="api_admin_feedback_update"),
    path("admin/analytics/", api.admin_dashboard, name="api_admin_analytics"),
    path("admin/students/<int:user_id>/", api.admin_student, name="api_admin_student"),
    path("admin/students/<int:user_id>/reset-password/", api.admin_reset_password, name="api_admin_reset_password"),
    path("admin/students/export/", api.admin_export, name="api_admin_export"),
]
