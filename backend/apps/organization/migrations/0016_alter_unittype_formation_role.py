from django.db import migrations, models


class Migration(migrations.Migration):
    """Choices only (the model's list no longer includes district and police station): no data is changed. Brings the migration history
    in line with the model so `makemigrations --check` passes."""

    dependencies = [("organization", "0015_remove_stray_draft_structure_change")]

    operations = [
        migrations.AlterField(
            model_name="unittype", name="formation_role",
            field=models.CharField(blank=True, choices=[
                ("ghq", "General Headquarters"), ("regional", "Regional command"), ("brigade", "Brigade"), ("battalion", "Battalion")],
                default="", max_length=10),
        ),
    ]
