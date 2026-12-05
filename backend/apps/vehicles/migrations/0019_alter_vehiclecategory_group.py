from django.db import migrations, models


class Migration(migrations.Migration):
    """Choices only (the model's list no longer includes police vehicles): no data is changed."""

    dependencies = [("vehicles", "0018_vehicle_incidents")]

    operations = [
        migrations.AlterField(
            model_name="vehiclecategory", name="group",
            field=models.CharField(choices=[
                ("utility", "Utility"), ("personnel_transport", "Personnel Transport"), ("general_transport", "General Transport"),
                ("protected_transport", "Protected Transport"), ("combat_vehicle", "Combat Vehicle"), ("other", "Other")],
                default="other", max_length=24),
        ),
    ]
