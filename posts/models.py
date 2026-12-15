from django.db import models
from django.utils.text import slugify
from ckeditor_uploader.fields import RichTextUploadingField

from users.models import User
from stages.models import Stage


class Post(models.Model):
    """
    Main Post model for user-generated content.
    """
    title = models.CharField(max_length=240)
    slug = models.SlugField(
        max_length=100, 
        null=True, 
        blank=True, 
        unique=True
    )
    body = RichTextUploadingField(blank=True)
    author = models.ForeignKey(
        User, 
        default=None, 
        null=True, 
        on_delete=models.SET_NULL, 
        related_name="posts"
    )
    stage = models.ForeignKey(
        Stage, 
        default=None, 
        null=True, 
        on_delete=models.SET_NULL,
        related_name="posts"
    )
    url = models.URLField("URL", max_length=256, blank=True)

    # OG image scraped from the submitted URL in the background after post creation
    og_image = models.URLField("OG Image URL", max_length=1024, blank=True, default='')
    
    # Timestamps (fixed: created_at should use auto_now_add, not auto_now)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Date Created')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Date Updated')
    
    # Status flags
    is_published = models.BooleanField(default=True)

    # Soft-deletion state — author self-deleted (tombstone shown on detail page).
    # Also sets is_published=False so it disappears from all feed queries automatically.
    deleted_by_author = models.BooleanField(default=False)

    # Explicit edit timestamp — only set when a user edits content, unlike auto_now updated_at
    edited_at = models.DateTimeField(null=True, blank=True)

    # View tracking
    view_count = models.PositiveIntegerField(default=0)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Post"
        verbose_name_plural = "Posts"
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['slug']),
            # Stage feed queries
            models.Index(fields=['stage', 'is_published', '-created_at']),
            # Author profile page
            models.Index(fields=['author', 'is_published', '-created_at']),
        ]
    
    def __str__(self):
        return f'{self.title} - {self.stage if self.stage else "No Stage"}'
    
    def save(self, *args, **kwargs):
        """Auto-generate slug from title if not provided."""
        if not self.slug:
            self.slug = slugify(self.title)
            # Ensure uniqueness
            original_slug = self.slug
            counter = 1
            while Post.objects.filter(slug=self.slug).exists():
                self.slug = f'{original_slug}-{counter}'
                counter += 1
        super().save(*args, **kwargs)
    
    @property
    def total_likes(self):
        """Return the count of likes for this post."""
        return self.likes.count()
    
    @property
    def total_dislikes(self):
        """Return the count of dislikes for this post."""
        return self.dislikes.count()
    
    @property
    def total_comments(self):
        """Return the count of comments for this post."""
        return self.comments.count()


class Like(models.Model):
    """
    Likes for posts.
    """
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name="liked_posts"
    )
    post = models.ForeignKey(
        Post, 
        on_delete=models.CASCADE, 
        related_name="likes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'post')
        verbose_name = "Like"
        verbose_name_plural = "Likes"
        indexes = [
            models.Index(fields=['post']),
            models.Index(fields=['user', 'post']),
        ]

    def __str__(self):
        return f"{self.user.username} liked {self.post.title}"


class DisLike(models.Model):
    """
    Dislikes for posts.
    """
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name="disliked_posts"
    )
    post = models.ForeignKey(
        Post, 
        on_delete=models.CASCADE, 
        related_name="dislikes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'post')
        verbose_name = "Dislike"
        verbose_name_plural = "Dislikes"
        indexes = [
            models.Index(fields=['post']),
            models.Index(fields=['user', 'post']),
        ]

    def __str__(self):
        return f"{self.user.username} disliked {self.post.title}"


class PostImage(models.Model):
    """
    Images attached to posts.
    """
    post = models.ForeignKey(
        Post, 
        default=None, 
        null=True, 
        related_name="images", 
        on_delete=models.CASCADE
    )
    image = models.ImageField(upload_to='post_media/', null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Post Image"
        verbose_name_plural = "Post Images"
        ordering = ['uploaded_at']

    def __str__(self):
        return f"Image for {self.post.title if self.post else 'Deleted Post'}"



class Poll(models.Model):
    post = models.OneToOneField(Post, on_delete=models.CASCADE, related_name='poll')
    question = models.CharField(max_length=300)
    closes_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.question


class PollChoice(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField(max_length=200)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.text


class PollVote(models.Model):
    choice = models.ForeignKey(PollChoice, on_delete=models.CASCADE, related_name='votes')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='poll_votes')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = (('choice', 'user'),)

    def __str__(self):
        return f'{self.user.username} → {self.choice.text}'


class PostFollow(models.Model):
    """User subscribes to a post — gets notified when new comments are added."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='followed_posts')
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='post_follows')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'post')
        indexes = [
            models.Index(fields=['post']),
            models.Index(fields=['user']),
        ]

    def __str__(self):
        return f'{self.user.username} follows {self.post.title}'