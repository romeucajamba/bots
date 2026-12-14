from django.contrib.auth import views as auth_views
from django.urls import path

from . import manage_views as m
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("dailys/", views.dailys, name="dailys"),
    path("members/", m.MemberList.as_view(), name="members"),
    path("members/new/", m.MemberCreate.as_view(), name="member_new"),
    path("members/<int:pk>/edit/", m.MemberUpdate.as_view(), name="member_edit"),
    path("teams/", m.TeamList.as_view(), name="teams"),
    path("teams/new/", m.TeamCreate.as_view(), name="team_new"),
    path("teams/<int:pk>/edit/", m.TeamUpdate.as_view(), name="team_edit"),
    path("projects/", m.ProjectList.as_view(), name="projects"),
    path("projects/new/", m.ProjectCreate.as_view(), name="project_new"),
    path("projects/<int:pk>/edit/", m.ProjectUpdate.as_view(), name="project_edit"),
    path("settings/", m.DailySettings.as_view(), name="settings"),
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]
