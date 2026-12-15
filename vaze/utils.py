"""
Shared utility functions used across multiple apps.
Centralised here to avoid copy-pasting the same helpers into every app.
"""

from django.core.cache import cache

from users.models import Notification


# Phrases so generic they add no information to a moderation reason.
_TAUTOLOGICAL_REASONS = {
    'moderator removal', 'removed', 'banned', 'rule violation',
    'violation', 'mod action', 'moderation', 'removal',
}


def clean_reason(reason):
    """Return reason only if it is meaningfully descriptive, else empty string."""
    if not reason or len(reason) < 5 or reason.lower().strip('.') in _TAUTOLOGICAL_REASONS:
        return ''
    return reason


def send_notification(recipient, sender, notification_type, text, link):
    """
    Create a Notification.  Centralised so callers do not repeat the same
    five keyword-argument block everywhere.

    recipient       — User instance to notify
    sender          — User instance (or None for system messages)
    notification_type — string matching Notification.NOTIFICATION_TYPES choices
    text            — human-readable notification text
    link            — relative URL to navigate to when tapped
    """
    if recipient is None:
        return None
    notif = Notification.objects.create(
        recipient=recipient,
        sender=sender,
        notification_type=notification_type,
        text=text,
        link=link,
    )
    # Invalidate the cached notification count so the recipient sees the new notification
    # within at most one poll cycle rather than waiting for TTL expiry.
    cache.delete(f'notif_count_{recipient.pk}')
    return notif
