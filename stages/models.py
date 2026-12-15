from django.db import models
from django.conf import settings


CATEGORY_GENERAL = 'general'
CATEGORY_ENTERTAINMENT = 'entertainment'
CATEGORY_SPORTS = 'sports'
CATEGORY_TECH = 'tech'
CATEGORY_CREATIVE = 'creative'
CATEGORY_INTERESTS = 'interests'

CATEGORY_CHOICES = [
    (CATEGORY_GENERAL, 'Nairaland General'),
    (CATEGORY_ENTERTAINMENT, 'Entertainment'),
    (CATEGORY_SPORTS, 'Sports'),
    (CATEGORY_TECH, 'Technology'),
    (CATEGORY_CREATIVE, 'Creative'),
    (CATEGORY_INTERESTS, 'Interests & Lifestyle'),
]

CATEGORY_META = {
    CATEGORY_GENERAL:       ('Nairaland General',    'fa-solid fa-globe'),
    CATEGORY_ENTERTAINMENT: ('Entertainment',         'fa-solid fa-film'),
    CATEGORY_SPORTS:        ('Sports',               'fa-solid fa-trophy'),
    CATEGORY_TECH:          ('Technology',           'fa-solid fa-microchip'),
    CATEGORY_CREATIVE:      ('Creative',             'fa-solid fa-palette'),
    CATEGORY_INTERESTS:     ('Interests & Lifestyle','fa-solid fa-star'),
}

CATEGORY_ORDER = [
    CATEGORY_GENERAL,
    CATEGORY_ENTERTAINMENT,
    CATEGORY_SPORTS,
    CATEGORY_TECH,
    CATEGORY_CREATIVE,
    CATEGORY_INTERESTS,
]


class Stage(models.Model):
    """
    Stage/Community model for organizing posts.
    Similar to subreddits or forums.
    """
    admin = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        related_name="owned_stages"
    )
    title = models.CharField(max_length=200, help_text="Full stage title")
    name = models.CharField(
        max_length=20, 
        unique=True,
        help_text="Short unique name for URL"
    )
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(
        upload_to='stages/', 
        blank=True,
        null=True,
        help_text="Stage cover image"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Membership tracking
    members_count = models.PositiveIntegerField(default=0)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='joined_stages',
        blank=True,
    )
    is_active = models.BooleanField(default=True)
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default=CATEGORY_GENERAL,
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Stage"
        verbose_name_plural = "Stages"
        indexes = [
            # Sidebar: filter active stages, ordered by member count
            models.Index(fields=['is_active', '-members_count']),
            models.Index(fields=['name']),
        ]
    
    def __str__(self):
        return f's/{self.name}'
    
    def save(self, *args, **kwargs):
        """Ensure name is lowercase and URL-friendly."""
        if self.name:
            self.name = self.name.lower().replace(' ', '_')
        super().save(*args, **kwargs)


class StageLastVisit(models.Model):
    """Tracks the last time a user visited a stage — used for unread-post dots."""
    user = models.ForeignKey(
        'users.User',
        on_delete=models.CASCADE,
        related_name='stage_visits',
    )
    stage = models.ForeignKey(
        Stage,
        on_delete=models.CASCADE,
        related_name='last_visits',
    )
    visited_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'stage')

    def __str__(self):
        return f'{self.user.username} visited s/{self.stage.name}'
