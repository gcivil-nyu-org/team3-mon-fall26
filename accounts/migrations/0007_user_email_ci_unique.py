"""#160: one account per email, ignoring case.

Sign-up only checks for an existing email before saving, so two sign-ups at the same moment (or a
superuser in the admin) could create Same@x.com and same@x.com. Login looks the email up and only
tries the first match, so the second account could never sign in. A unique index on the lowercased
email closes that gap in the database. Blank emails are left out, since staff accounts made with
createsuperuser may not have one.

If accounts already share an email, the migration stops with their emails listed, so someone can
give each account its own email in the admin before the index is added.
"""

from django.conf import settings
from django.db import migrations
from django.db.models import Count
from django.db.models.functions import Lower

INDEX = 'auth_user_email_ci_unique'


def user_model(apps):
    return apps.get_model(*settings.AUTH_USER_MODEL.split('.'))


def check_for_duplicates(apps):
    duplicates = list(
        user_model(apps)
        .objects.exclude(email='')
        .annotate(email_lower=Lower('email'))
        .values('email_lower')
        .annotate(accounts=Count('pk'))
        .filter(accounts__gt=1)
        .values_list('email_lower', flat=True)
    )
    if duplicates:
        raise RuntimeError(
            'These emails belong to more than one account. Give each account its own email '
            f'in the admin, then run the migration again: {", ".join(sorted(duplicates))}'
        )


def add_index(apps, schema_editor):
    check_for_duplicates(apps)
    qn = schema_editor.quote_name
    table = user_model(apps)._meta.db_table
    schema_editor.execute(
        f"CREATE UNIQUE INDEX {qn(INDEX)} ON {qn(table)} (LOWER({qn('email')})) WHERE {qn('email')} <> ''"
    )


def drop_index(apps, schema_editor):
    schema_editor.execute(f'DROP INDEX {schema_editor.quote_name(INDEX)}')


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0006_administrators_group'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(add_index, drop_index),
    ]
