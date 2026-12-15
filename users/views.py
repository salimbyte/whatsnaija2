from django.contrib.auth import authenticate, login, logout, get_user_model, update_session_auth_hash
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.forms import PasswordChangeForm
from django.db import transaction
from django.db.models import Count, F

from django.core.cache import cache

from .forms import UserRegistrationForm, UserLoginForm, UserProfileForm, UserUpdateForm
from .models import UserProfile, Follow, UserBlock
from stages.models import Stage
from vaze.utils import send_notification

User = get_user_model()


def register(request):
    """
    Handles user registration with proper form validation.
    """
    if request.user.is_authenticated:
        return redirect('/')
    
    if request.method == "POST":
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = True
            user.save()
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            return redirect("users:onboarding")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
    else:
        form = UserRegistrationForm()
    
    return render(request, "users/register.html", {"form": form})


def login_user(request):
    """
    Handles user authentication.
    """
    if request.user.is_authenticated:
        return redirect("/")

    if request.method == "POST":
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                login(request, user)
                messages.success(request, f"Welcome back, {user.username}!")
                next_url = request.GET.get('next', '/')
                return redirect(next_url)
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = UserLoginForm()

    return render(request, "users/login.html", {"form": form})


@login_required
def logout_user(request):
    """
    Handles user logout.
    """
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect("/")


def user(request, username):
    """
    Display user profile page.
    """
    user_obj = get_object_or_404(User, username=username)
    profile, _ = UserProfile.objects.get_or_create(user=user_obj)
    
    # Increment profile views (but not for the profile owner)
    if request.user != user_obj:
        UserProfile.objects.filter(pk=profile.pk).update(profile_views=F('profile_views') + 1)
    
    # Fetch all published posts, reuse the same queryset for both the list and count
    posts_qs = user_obj.posts.filter(is_published=True)
    posts_count = posts_qs.count()
    posts = posts_qs.select_related('stage', 'author').prefetch_related('images').annotate(
        comment_count=Count('comments', distinct=True),
        like_count=Count('likes', distinct=True)
    ).order_by('-created_at')[:20]
    comments = user_obj.comments.filter(is_anon=False).select_related('post').order_by('-created_at')[:40]

    # Fetch both follow counts in one annotated query instead of two COUNT queries
    user_counts = User.objects.filter(pk=user_obj.pk).annotate(
        followers_count=Count('followers', distinct=True),
        following_count=Count('following', distinct=True),
    ).values('followers_count', 'following_count').first()
    followers_count = user_counts['followers_count']
    following_count = user_counts['following_count']
    is_following = False
    mutual_followers = []
    if request.user.is_authenticated and request.user != user_obj:
        is_following = Follow.objects.filter(follower=request.user, following=user_obj).exists()
        user_following_ids = Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
        mutual_followers = list(
            Follow.objects.filter(following=user_obj, follower_id__in=user_following_ids)
            .select_related('follower', 'follower__profile')[:5]
        )

    active_stages = Stage.objects.filter(
        is_active=True,
        posts__author=user_obj,
        posts__is_published=True,
    ).only('name', 'title', 'image', 'members_count').distinct().order_by('-members_count')[:6]

    context = {
        'profile_user': user_obj,
        'profile': profile,
        'posts': posts,
        'posts_count': posts_count,
        'comments': comments,
        'followers_count': followers_count,
        'following_count': following_count,
        'is_following': is_following,
        'mutual_followers': mutual_followers,
        'active_stages': active_stages,
    }
    
    return render(request, "users/user.html", context)


@login_required
def edit_profile(request):
    """
    Edit user profile information.
    """
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = UserProfileForm(
            request.POST, 
            request.FILES, 
            instance=profile
        )
        
        if user_form.is_valid() and profile_form.is_valid():
            with transaction.atomic():
                user_form.save()
                profile_form.save()
            messages.success(request, "Profile updated successfully!")
            return redirect('profiles:user_profile', username=request.user.username)
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = UserProfileForm(instance=profile)
    
    context = {
        'user_form': user_form,
        'profile_form': profile_form,
        'profile': profile,
    }
    
    return render(request, "users/edit.html", context)


@login_required
@require_POST
def toggle_follow(request, username):
    """Toggle follow/unfollow a user via AJAX."""
    target_user = get_object_or_404(User, username=username)

    if target_user == request.user:
        return JsonResponse({'error': 'You cannot follow yourself.'}, status=400)

    deleted_count, _ = Follow.objects.filter(follower=request.user, following=target_user).delete()
    if deleted_count:
        action = 'unfollowed'
    else:
        Follow.objects.create(follower=request.user, following=target_user)
        # Create notification
        send_notification(
            recipient=target_user,
            sender=request.user,
            notification_type='follow',
            text=f'{request.user.username} started following you',
            link=f'/{request.user.username}/',
        )
        action = 'followed'

    follower_count = target_user.followers.count()
    return JsonResponse({
        'action': action,
        'following': action == 'followed',
        'followers_count': follower_count,
    })




@login_required
@require_POST
def toggle_block(request, username):
    """Toggle block/unblock a user via AJAX."""
    target_user = get_object_or_404(User, username=username)
    if target_user == request.user:
        return JsonResponse({'error': 'You cannot block yourself.'}, status=400)
    deleted, _ = UserBlock.objects.filter(blocker=request.user, blocked=target_user).delete()
    if deleted:
        return JsonResponse({'blocked': False})
    UserBlock.objects.create(blocker=request.user, blocked=target_user)
    return JsonResponse({'blocked': True})


@login_required
def notifications(request):
    """Display user notifications."""
    from collections import Counter
    notifs = list(request.user.notifications.select_related('sender', 'sender__profile').order_by('-created_at')[:50])
    # Derive unread count from the fetched list — avoids a separate COUNT query
    unread_count = sum(1 for n in notifs if not n.is_read)
    sidebar_stages = Stage.objects.filter(is_active=True).only('name', 'title', 'image', 'members_count').order_by('-members_count')[:14]
    type_counts = Counter(n.notification_type for n in notifs)

    return render(request, 'users/notifications.html', {
        'notifications': notifs,
        'unread_count': unread_count,
        'stages': sidebar_stages,
        'type_counts': type_counts,
    })


@login_required
@require_POST
def mark_all_read(request):
    """AJAX: Mark all notifications as read."""
    updated = request.user.notifications.filter(is_read=False).update(is_read=True)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'marked': updated})
    return redirect('notifications')


@login_required
def notifications_count(request):
    """AJAX: Return unread counts + latest unread notifications for real-time display."""
    cache_key = f'notif_count_{request.user.pk}'
    cached = cache.get(cache_key)
    if cached is not None:
        return JsonResponse(cached)

    count = request.user.notifications.filter(is_read=False).count()

    latest_qs = (
        request.user.notifications
        .filter(is_read=False)
        .select_related('sender')
        .order_by('-created_at')[:5]
    )
    latest = []
    for n in latest_qs:
        avatar_url = ''
        if n.sender:
            try:
                if n.sender.profile.avatar:
                    avatar_url = n.sender.profile.avatar.url
            except Exception:
                pass
        latest.append({
            'id': n.id,
            'type': n.notification_type,
            'text': n.text,
            'link': n.link or '',
            'sender': n.sender.username if n.sender else '',
            'sender_initial': (n.sender.username[0].upper() if n.sender else ''),
            'avatar_url': avatar_url,
        })

    data = {'count': count, 'latest': latest}
    cache.set(cache_key, data, timeout=15)
    return JsonResponse(data)


@login_required
def change_password(request):
    """Change user password."""
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Password changed successfully!')
            return redirect('users:edit_profile')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = PasswordChangeForm(request.user)

    return render(request, 'users/change_password.html', {'form': form})


