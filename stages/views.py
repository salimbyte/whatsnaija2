from django.shortcuts import render, redirect, get_object_or_404
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth import get_user_model

from stages.models import Stage, CATEGORY_ORDER, CATEGORY_META
from stages.forms import StageForm
from posts.models import Post

User = get_user_model()


def communities_list(request):
    """Browse all active communities grouped by category with live search."""
    stages = list(
        Stage.objects.filter(is_active=True).annotate(
            post_count=Count('posts', filter=Q(posts__is_published=True), distinct=True),
        ).order_by('category', '-members_count', 'name')
    )

    is_member_map = {}
    if request.user.is_authenticated:
        joined_ids = set(request.user.joined_stages.values_list('pk', flat=True))
        is_member_map = {s.pk: (s.pk in joined_ids) for s in stages}

    # Build ordered category groups: [(label, icon, [stages]), ...]
    grouped_stages = []
    for cat_key in CATEGORY_ORDER:
        label, icon = CATEGORY_META[cat_key]
        cat_stages = [s for s in stages if s.category == cat_key]
        if cat_stages:
            grouped_stages.append((label, icon, cat_stages))

    return render(request, 'stages/communities.html', {
        'stages': stages,
        'grouped_stages': grouped_stages,
        'is_member_map': is_member_map,
    })


def stage_page(request, stage_name):
    """Display a stage with its posts"""
    stage = get_object_or_404(Stage, name=stage_name)

    # Get all stages for sidebar
    all_stages = Stage.objects.filter(is_active=True).order_by('-members_count')[:30]

    # Get posts for this stage — annotate comment count instead of prefetching all comments
    posts = Post.objects.filter(
        stage=stage, is_published=True
    ).select_related('author', 'stage').prefetch_related('images').annotate(
        comment_count=Count('comments', distinct=True),
        like_count=Count('likes', distinct=True)
    )

    # Get sorting parameter — default to popular (Hot) for consistency with homepage
    sort_by = request.GET.get('sort', 'popular')

    if sort_by == 'popular' or sort_by == 'top':
        posts = posts.order_by('-like_count', '-created_at')
    else:  # new
        posts = posts.order_by('-created_at')

    # Pagination
    paginator = Paginator(posts, 20)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    context = {
        "stage": stage,
        "posts": page_obj,
        "post_count": paginator.count,
        "sort_by": sort_by,
        "all_stages": all_stages,
        "is_member": stage.members.filter(pk=request.user.pk).exists() if request.user.is_authenticated else False,
    }

    return render(request, "stages/stage.html", context)


@login_required(login_url='/users/login/')
@require_POST
def join_stage(request, stage_name):
    """Toggle membership of the current user in a stage."""
    stage = get_object_or_404(Stage, name=stage_name)
    user = request.user
    if stage.members.filter(pk=user.pk).exists():
        stage.members.remove(user)
        # Decrement via F() to avoid races; floor at 0
        Stage.objects.filter(pk=stage.pk, members_count__gt=0).update(
            members_count=F('members_count') - 1
        )
        joined = False
    else:
        stage.members.add(user)
        Stage.objects.filter(pk=stage.pk).update(members_count=F('members_count') + 1)
        joined = True
    stage.refresh_from_db(fields=['members_count'])
    return JsonResponse({'joined': joined, 'members_count': stage.members_count})


@login_required(login_url='/users/login/')
def create_stage(request):
    """Create a new stage/community. Staff only."""
    if not request.user.is_staff:
        messages.error(request, "Only staff can create communities.")
        return redirect('popular')
    if request.method == 'POST':
        form = StageForm(request.POST, request.FILES)
        if form.is_valid():
            stage = form.save(commit=False)
            stage.admin = request.user
            stage.save()
            messages.success(request, f"Community s/{stage.name} created!")
            return redirect('stages:stage_page', stage_name=stage.name)
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = StageForm()

    return render(request, 'stages/create.html', {'form': form})


@login_required(login_url='/users/login/')
def edit_stage(request, stage_name):
    """Edit an existing stage (admin or staff only)."""
    stage = get_object_or_404(Stage, name=stage_name)

    if not request.user.is_staff:
        messages.error(request, "Only staff can edit community settings.")
        return redirect('stages:stage_page', stage_name=stage.name)

    if request.method == 'POST':
        form = StageForm(request.POST, request.FILES, instance=stage)
        if form.is_valid():
            updated = form.save(commit=False)
            if request.user.is_staff:
                updated.is_active = request.POST.get('is_active') == 'on'
            updated.save()
            messages.success(request, "Community updated!")
            return redirect('stages:stage_page', stage_name=stage.name)
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = StageForm(instance=stage)

    return render(request, 'stages/edit.html', {'form': form, 'stage': stage})
