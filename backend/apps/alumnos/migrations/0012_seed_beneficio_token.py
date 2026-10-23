import uuid
from django.db import migrations


def seed_tokens(apps, schema_editor):
    Alumno = apps.get_model('alumnos', 'Alumno')
    for a in Alumno.objects.filter(beneficio_token__isnull=True).only('id'):
        Alumno.objects.filter(pk=a.pk).update(beneficio_token=uuid.uuid4().hex)


def unseed(apps, schema_editor):
    Alumno = apps.get_model('alumnos', 'Alumno')
    Alumno.objects.update(beneficio_token=None)


class Migration(migrations.Migration):

    dependencies = [
        ('alumnos', '0011_comercio_alumno_beneficio_token_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_tokens, unseed),
    ]
