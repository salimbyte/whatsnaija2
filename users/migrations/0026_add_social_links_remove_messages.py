from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0025_userprofile_onboarding_interests'),
    ]

    operations = [
        # Delete MessageReaction first (it has a FK to Message)
        migrations.DeleteModel(
            name='MessageReaction',
        ),
        migrations.DeleteModel(
            name='Message',
        ),
        migrations.AddField(
            model_name='userprofile',
            name='instagram_handle',
            field=models.CharField(blank=True, help_text='Instagram username without @', max_length=50, null=True),
        ),
        migrations.AddField(
            model_name='userprofile',
            name='other_link',
            field=models.URLField(blank=True, help_text='Any other link (Telegram, TikTok, personal site, etc.)', max_length=300, null=True),
        ),
        migrations.AddField(
            model_name='userprofile',
            name='twitter_handle',
            field=models.CharField(blank=True, help_text='Twitter/X username without @', max_length=50, null=True),
        ),
        migrations.AddField(
            model_name='userprofile',
            name='whatsapp_number',
            field=models.CharField(blank=True, help_text='Phone number including country code, e.g. +2348012345678', max_length=30, null=True),
        ),
        migrations.AlterField(
            model_name='notification',
            name='notification_type',
            field=models.CharField(choices=[('like', 'Post Liked'), ('comment', 'New Comment'), ('reply', 'Comment Reply'), ('follow', 'New Follower'), ('mention', 'Mentioned'), ('mod_add', 'Added as Moderator'), ('mod_remove', 'Removed as Moderator'), ('stage_ban', 'Stage Banned'), ('stage_unban', 'Stage Unbanned'), ('site_ban', 'Site Banned'), ('site_unban', 'Site Unbanned'), ('post_removed', 'Post Removed by Mod'), ('mod_warn', 'Warning from Moderator'), ('appeal_filed', 'Appeal Filed'), ('appeal_approved', 'Appeal Approved'), ('appeal_denied', 'Appeal Denied')], max_length=20),
        ),
    ]
