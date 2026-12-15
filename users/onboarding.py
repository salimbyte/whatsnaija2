from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from stages.models import Stage, CATEGORY_META, CATEGORY_ORDER
from posts.models import Post


@login_required
def onboarding(request):
    user_profile = request.user.profile
    if user_profile.onboarding_interests.exists():
        return redirect('users:onboarding_done')

    all_stages = list(Stage.objects.filter(is_active=True).order_by('title'))

    # Group stages by category in the defined display order
    groups = []
    for cat_key in CATEGORY_ORDER:
        cat_stages = [s for s in all_stages if s.category == cat_key]
        if cat_stages:
            label, icon = CATEGORY_META[cat_key]
            groups.append({'key': cat_key, 'label': label, 'icon': icon, 'stages': cat_stages})

    if request.method == 'POST':
        picks = request.POST.getlist('interests')
        if not picks:
            messages.error(request, "Please select at least one community to continue.")
            return render(request, 'users/onboarding.html', {'groups': groups})
        selected = Stage.objects.filter(id__in=picks)
        user_profile.onboarding_interests.set(selected)
        user_profile.save()
        return redirect('users:onboarding_done')

    return render(request, 'users/onboarding.html', {'groups': groups})


@login_required
def onboarding_done(request):
    user_profile = request.user.profile
    stages = list(user_profile.onboarding_interests.all())
    posts = (
        Post.objects
        .filter(stage__in=stages, is_published=True)
        .select_related('author', 'stage')
        .order_by('-created_at')[:12]
    )
    return render(request, 'users/onboarding_done.html', {
        'stages': stages,
        'posts': posts,
    })
