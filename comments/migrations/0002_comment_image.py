from django.db import migrations


class Migration(migrations.Migration):
    # image field was already included in 0001_initial — this migration is a no-op.

    dependencies = [
        ('comments', '0001_initial'),
    ]

    operations = [
    ]
