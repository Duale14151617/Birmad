import uuid

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F, Q


class Migration(migrations.Migration):
    initial = True
    dependencies = [("organization", "0015_remove_stray_draft_structure_change")]

    operations = [
        migrations.CreateModel(
            name="CallOut",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("reference", models.CharField(blank=True, max_length=40)),
                ("category", models.CharField(blank=True, max_length=60)),
                ("location", models.CharField(blank=True, max_length=200)),
                ("summary", models.CharField(blank=True, max_length=500)),
                ("received_at", models.DateTimeField()),
                ("responded_at", models.DateTimeField(blank=True, null=True)),
                ("arrived_at", models.DateTimeField(blank=True, null=True)),
                ("closed_at", models.DateTimeField(blank=True, null=True)),
                ("members_sent", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("outcome", models.CharField(blank=True, max_length=300)),
                ("created_by_username", models.CharField(blank=True, max_length=150)),
                ("version", models.PositiveIntegerField(default=1)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("org_unit", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="organization.organizationalunit")),
            ],
            options={"db_table": "callouts", "ordering": ["-received_at", "id"]},
        ),
        migrations.AddIndex(model_name="callout", index=models.Index(fields=["org_unit", "received_at"], name="callout_unit_received_idx")),
        migrations.AddConstraint(model_name="callout", constraint=models.CheckConstraint(
            condition=Q(responded_at__isnull=True) | Q(responded_at__gte=F("received_at")), name="callout_responded_after_received")),
        migrations.AddConstraint(model_name="callout", constraint=models.CheckConstraint(
            condition=Q(arrived_at__isnull=True) | Q(responded_at__isnull=False), name="callout_arrived_needs_responded")),
        migrations.AddConstraint(model_name="callout", constraint=models.CheckConstraint(
            condition=Q(closed_at__isnull=True) | Q(arrived_at__isnull=False), name="callout_closed_needs_arrived")),
    ]
