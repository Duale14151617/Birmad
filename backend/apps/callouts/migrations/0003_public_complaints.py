import uuid

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [("callouts", "0002_dispatch_and_force"), ("organization", "0015_remove_stray_draft_structure_change")]

    operations = [
        migrations.CreateModel(
            name="PublicComplaint",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("received_on", models.DateField()),
                ("channel", models.CharField(choices=[("in_person", "In Person"), ("phone", "Phone"), ("letter", "Letter"), ("sms", "Sms"), ("other", "Other")], max_length=12)),
                ("category", models.CharField(choices=[("conduct", "Conduct"), ("force", "Force"), ("property", "Property"), ("delay", "Delay"), ("corruption", "Corruption"), ("other", "Other")], max_length=12)),
                ("outcome", models.CharField(blank=True, choices=[("substantiated", "Substantiated"), ("not_substantiated", "Not Substantiated"), ("resolved", "Resolved"), ("referred", "Referred"), ("withdrawn", "Withdrawn")], max_length=20)),
                ("closed_on", models.DateField(blank=True, null=True)),
                ("created_by_username", models.CharField(blank=True, max_length=150)),
                ("closed_by_username", models.CharField(blank=True, max_length=150)),
                ("version", models.PositiveIntegerField(default=1)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("org_unit", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="organization.organizationalunit")),
            ],
            options={"db_table": "callout_public_complaints", "ordering": ["-received_on", "id"]},
        ),
        migrations.AddIndex(model_name="publiccomplaint", index=models.Index(fields=["org_unit", "received_on"], name="complaint_unit_date_idx")),
        migrations.AddConstraint(model_name="publiccomplaint", constraint=models.CheckConstraint(
            condition=Q(outcome="", closed_on__isnull=True) | (~Q(outcome="") & Q(closed_on__isnull=False)), name="complaint_close_complete")),
    ]
