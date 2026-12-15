from django.utils import timezone
from django.http import Http404
from django.shortcuts import redirect, render

from users.models import UserProfile


class Custom404Middleware:
    """
    Renders the branded 404 template for Http404 exceptions regardless of
    DEBUG setting, bypassing Django's technical 404 debug page.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, Http404):
            return render(request, '404.html', status=404)
        return None


class LastSeenMiddleware:
    """
    Updates the user's last_seen timestamp on every request.
    Throttled to once per minute to avoid excessive DB writes.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if request.user.is_authenticated:
            # Only update once per minute (stored in session)
            last_update = request.session.get('last_seen_update', 0)
            now_ts = int(timezone.now().timestamp())

            if now_ts - last_update > 60:
                try:
                    profile, _ = UserProfile.objects.get_or_create(user=request.user)
                    # Accumulate online time — if last_seen is within 5 min,
                    # add the elapsed seconds to total_time_online
                    if profile.last_seen:
                        gap = now_ts - int(profile.last_seen.timestamp())
                        if gap <= 300:  # 5 minutes = still "online"
                            profile.total_time_online += gap
                    profile.last_seen = timezone.now()
                    profile.save(update_fields=['last_seen', 'total_time_online'])
                    request.session['last_seen_update'] = now_ts
                except Exception:
                    pass

        return response


class OnboardingRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Allow onboarding, logout, admin, static/media
            from django.urls import reverse
            allowed = [
                reverse('users:onboarding'),
                reverse('users:onboarding_done'),
                reverse('users:logout'),
            ]
            if (
                not request.user.profile.onboarding_interests.exists()
                and not any(request.path.startswith(url) for url in allowed)
                and not request.path.startswith('/admin/')
                and not request.path.startswith('/static/')
                and not request.path.startswith('/media/')
            ):
                return redirect('users:onboarding')
        return self.get_response(request)
