from django.urls import path
from . import views
from .onboarding import onboarding, onboarding_done

app_name = 'users'

urlpatterns = [
    path("login/", views.login_user, name="login"),
    path("register/", views.register, name="register"),
    path("logout/", views.logout_user, name="logout"),
    path("profile/edit/", views.edit_profile, name="edit_profile"),
    path("password/change/", views.change_password, name="change_password"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/mark-read/", views.mark_all_read, name="mark_all_read"),
    path("notifications/count/", views.notifications_count, name="notifications_count"),
    path("follow/<str:username>/", views.toggle_follow, name="toggle_follow"),
    path("block/<str:username>/", views.toggle_block, name="toggle_block"),
    path("onboarding/", onboarding, name="onboarding"),
    path("onboarding/done/", onboarding_done, name="onboarding_done"),
]
