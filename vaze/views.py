from django.shortcuts import render
from django.http import HttpResponseNotFound
from django.core.paginator import Paginator
from django.utils import timezone
from django.db.models import Count, Q
from django.core.cache import cache
from datetime import timedelta

from posts.models import Post
from stages.models import Stage
from users.models import User


_SIDEBAR_CACHE_KEY = 'sidebar_ctx'
_SIDEBAR_CACHE_TTL = 120  # seconds


def _build_sidebar_context():
    """Shared helper that builds sidebar data for all index views."""
    cached = cache.get(_SIDEBAR_CACHE_KEY)
    if cached is not None:
        return cached
    seven_days_ago = timezone.now() - timedelta(days=7)
    trending_stages = Stage.objects.filter(is_active=True).only(
        'name', 'title', 'image', 'members_count'
    ).annotate(
        recent_post_count=Count(
            'posts',
            filter=Q(posts__created_at__gte=seven_days_ago, posts__is_published=True)
        )
    ).filter(recent_post_count__gte=2).order_by('-recent_post_count')[:5]

    stages = Stage.objects.filter(is_active=True).only(
        'name', 'title', 'image', 'members_count', 'created_at'
    ).annotate(
        post_count=Count('posts', filter=Q(posts__is_published=True))
    ).order_by('-members_count', '-created_at')[:30]


    total_posts = Post.objects.filter(is_published=True).count()
    total_users = User.objects.filter(is_active=True).count()
    stage_count = Stage.objects.filter(is_active=True).count()

    week_ago = timezone.now() - timedelta(days=7)
    latest_users = list(
        User.objects.filter(is_active=True)
        .select_related('profile')
        .order_by('-date_joined')[:8]
    )
    new_member_count = User.objects.filter(
        is_active=True, date_joined__gte=week_ago
    ).count()

    result = {
        'trending_stages': trending_stages,
        'stages': stages,
        'total_posts': total_posts,
        'total_users': total_users,
        'stage_count': stage_count,
        'latest_users': latest_users,
        'new_member_count': new_member_count,
    }
    cache.set(_SIDEBAR_CACHE_KEY, result, timeout=_SIDEBAR_CACHE_TTL)
    return result


def index(request):
    """
    Homepage view — defaults to Hot (popular) sort.
    """
    # FEED BLENDING LOGIC (CORRECTED)
    FEED_SIZE = 20
    BLEND_RATIO = 0.7
    CORE_CATEGORIES = ['general', 'entertainment', 'tech', 'sports', 'politics', 'news']
    def get_core_stages():
        return list(Stage.objects.filter(category__in=CORE_CATEGORIES, is_active=True))

    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        if profile and profile.onboarding_interests.exists():
            user_stages = set(profile.onboarding_interests.all()) | set(get_core_stages())
            # Fetch more than needed for blending
            user_posts = list(Post.objects.filter(
                is_published=True,
                stage__in=user_stages
            ).defer('body').annotate(
                comment_count=Count('comments', distinct=True),
                like_count=Count('likes', distinct=True),
                image_count=Count('images', distinct=True),
            ).select_related('author', 'stage').prefetch_related('images').order_by('-like_count', '-created_at')[:FEED_SIZE*2])
            global_posts = list(Post.objects.filter(
                is_published=True,
            ).exclude(pk__in=[p.pk for p in user_posts]).defer('body').annotate(
                comment_count=Count('comments', distinct=True),
                like_count=Count('likes', distinct=True),
                image_count=Count('images', distinct=True),
            ).select_related('author', 'stage').prefetch_related('images').order_by('-like_count', '-created_at')[:FEED_SIZE*2])
            # Blend: 70% user, 30% global, deduped
            n_user = int(FEED_SIZE * BLEND_RATIO)
            n_global = FEED_SIZE - n_user
            posts_list = user_posts[:n_user] + [p for p in global_posts if p.pk not in {x.pk for x in user_posts}][:n_global]
            # Fill up if still short
            if len(posts_list) < FEED_SIZE:
                more = [p for p in global_posts if p.pk not in {x.pk for x in posts_list}][:FEED_SIZE-len(posts_list)]
                posts_list += more
        else:
            posts_list = list(Post.objects.filter(
                is_published=True,
            ).defer('body').annotate(
                comment_count=Count('comments', distinct=True),
                like_count=Count('likes', distinct=True),
                image_count=Count('images', distinct=True),
            ).select_related('author', 'stage').prefetch_related('images').order_by('-like_count', '-created_at'))
    else:
        posts_list = list(Post.objects.filter(
            is_published=True,
        ).defer('body').annotate(
            comment_count=Count('comments', distinct=True),
            like_count=Count('likes', distinct=True),
            image_count=Count('images', distinct=True),
        ).select_related('author', 'stage').prefetch_related('images').order_by('-like_count', '-created_at'))

    paginator = Paginator(posts_list, 16)
    page_number = request.GET.get('page', 1)
    posts = paginator.get_page(page_number)

    context = _build_sidebar_context()
    context.update({
        "posts": posts,
        "view_type": "popular",
    })
    return render(request, "index.html", context)


def popular(request):
    """
    View for popular posts sorted by likes.
    """
    # Personalized feed for onboarded users
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        if profile and profile.onboarding_interests.exists():
            posts_list = Post.objects.filter(
                is_published=True,
                stage__in=profile.onboarding_interests.all()
            ).defer('body').annotate(
                like_count=Count('likes', distinct=True),
                comment_count=Count('comments', distinct=True),
                image_count=Count('images', distinct=True),
            ).select_related('author', 'stage').prefetch_related('images').order_by('-like_count', '-created_at')
    else:
        posts_list = Post.objects.filter(
            is_published=True,
        ).defer('body').annotate(
            like_count=Count('likes', distinct=True),
            comment_count=Count('comments', distinct=True),
            image_count=Count('images', distinct=True),
        ).select_related('author', 'stage').prefetch_related('images').order_by('-like_count', '-created_at')

    paginator = Paginator(posts_list, 16)
    page_number = request.GET.get('page', 1)
    posts = paginator.get_page(page_number)

    context = _build_sidebar_context()
    context.update({
        "posts": posts,
        "view_type": "popular",
    })
    return render(request, "index.html", context)


def top(request):
    """
    View for top posts — highest liked in the last 24 hours.
    """
    # Personalized feed for onboarded users
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        if profile and profile.onboarding_interests.exists():
            posts_list = Post.objects.filter(
                is_published=True,
                stage__in=profile.onboarding_interests.all()
            ).defer('body').annotate(
                like_count=Count('likes', distinct=True),
                comment_count=Count('comments', distinct=True),
                image_count=Count('images', distinct=True),
            ).select_related('author', 'stage').prefetch_related('images').order_by('-like_count', '-created_at')
    else:
        twenty_four_hours_ago = timezone.now() - timedelta(hours=24)
        posts_list = Post.objects.filter(
            is_published=True,
            created_at__gte=twenty_four_hours_ago
        ).defer('body').annotate(
            like_count=Count('likes', distinct=True),
            comment_count=Count('comments', distinct=True),
            image_count=Count('images', distinct=True),
        ).select_related('author', 'stage').prefetch_related('images').order_by('-like_count', '-created_at')

    paginator = Paginator(posts_list, 16)
    page_number = request.GET.get('page', 1)
    posts = paginator.get_page(page_number)

    context = _build_sidebar_context()
    context.update({
        "posts": posts,
        "view_type": "top",
    })
    return render(request, "index.html", context)


def newest(request):
    """
    View for newest posts, sorted by creation date.
    """
    # Personalized feed for onboarded users
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        if profile and profile.onboarding_interests.exists():
            posts_list = Post.objects.filter(
                is_published=True,
                stage__in=profile.onboarding_interests.all()
            ).defer('body').annotate(
                comment_count=Count('comments', distinct=True),
                like_count=Count('likes', distinct=True),
                image_count=Count('images', distinct=True),
            ).select_related('author', 'stage').prefetch_related('images').order_by('-created_at')
    else:
        posts_list = Post.objects.filter(
            is_published=True,
        ).defer('body').annotate(
            comment_count=Count('comments', distinct=True),
            like_count=Count('likes', distinct=True),
            image_count=Count('images', distinct=True),
        ).select_related('author', 'stage').prefetch_related('images').order_by('-created_at')

    paginator = Paginator(posts_list, 16)
    page_number = request.GET.get('page', 1)
    posts = paginator.get_page(page_number)

    context = _build_sidebar_context()
    context.update({
        "posts": posts,
        "view_type": "newest",
    })
    return render(request, "index.html", context)


def trending(request):
    """
    Trending posts — ranked by engagement velocity (likes + comments + views) in the last 48 hours.
    """
    cutoff = timezone.now() - timedelta(hours=48)
    # Personalized feed for onboarded users
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        if profile and profile.onboarding_interests.exists():
            posts_list = Post.objects.filter(
                is_published=True,
                stage__in=profile.onboarding_interests.all()
            ).defer('body').annotate(
                recent_likes=Count('likes', filter=Q(likes__created_at__gte=cutoff), distinct=True),
                recent_comments=Count('comments', filter=Q(comments__created_at__gte=cutoff), distinct=True),
                like_count=Count('likes', distinct=True),
                comment_count=Count('comments', distinct=True),
                image_count=Count('images', distinct=True),
            ).select_related('author', 'stage').prefetch_related('images').order_by(
                '-recent_likes', '-recent_comments', '-view_count', '-created_at'
            )
    else:
        posts_list = Post.objects.filter(
            is_published=True,
            created_at__gte=cutoff,
        ).defer('body').annotate(
            recent_likes=Count('likes', filter=Q(likes__created_at__gte=cutoff), distinct=True),
            recent_comments=Count('comments', filter=Q(comments__created_at__gte=cutoff), distinct=True),
            like_count=Count('likes', distinct=True),
            comment_count=Count('comments', distinct=True),
            image_count=Count('images', distinct=True),
        ).select_related('author', 'stage').prefetch_related('images').order_by(
            '-recent_likes', '-recent_comments', '-view_count', '-created_at'
        )

    paginator = Paginator(posts_list, 16)
    page_number = request.GET.get('page', 1)
    posts = paginator.get_page(page_number)

    context = _build_sidebar_context()
    context.update({
        "posts": posts,
        "view_type": "trending",
    })
    return render(request, "index.html", context)


def rules_page(request):
    """
    Display site rules.
    """
    return render(request, "rules.html")


def donate_page(request):
    """
    Display donation/support page.
    """
    return render(request, "donate.html")


def terms_page(request):
    """
    Display Terms of Service page.
    """
    return render(request, "terms.html")


def page_not_found(request, exception=None):
    """Custom 404 handler — renders the branded 404 page."""
    return render(request, '404.html', status=404)

