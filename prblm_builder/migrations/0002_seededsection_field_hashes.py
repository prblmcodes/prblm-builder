from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("prblm_builder", "0001_seeded_sections"),
    ]

    operations = [
        migrations.AddField(
            model_name="seededsection",
            name="field_hashes",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
