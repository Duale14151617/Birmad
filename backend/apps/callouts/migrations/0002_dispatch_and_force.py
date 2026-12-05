import uuid

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [
        ("callouts", "0001_initial"),
        ("organization", "0015_remove_stray_draft_structure_change"),
        ("personnel", "0012_strength_snapshot"),
        ("logistics", "0008_stocktakes"),
    ]

    operations = [
        migrations.CreateModel(
            name="DispatchSender",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("phone_key", models.CharField(max_length=20)),
                ("label", models.CharField(blank=True, max_length=100)),
                ("active", models.BooleanField(default=True)),
                ("created_by_username", models.CharField(blank=True, max_length=150)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("switched_off_at", models.DateTimeField(blank=True, null=True)),
                ("version", models.PositiveIntegerField(default=1)),
            ],
            options={"db_table": "callout_dispatch_senders", "ordering": ["label", "phone_key"]},
        ),
        migrations.AddConstraint(model_name="dispatchsender", constraint=models.UniqueConstraint(
            condition=Q(active=True), fields=("phone_key",), name="dispatch_one_active_sender_per_phone")),
        migrations.CreateModel(
            name="ForceReport",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("kind", models.CharField(choices=[("discharge_operational", "Discharge Operational"), ("discharge_warning", "Discharge Warning"), ("discharge_accidental", "Discharge Accidental"), ("force_physical", "Force Physical"), ("force_other", "Force Other")], max_length=24)),
                ("occurred_at", models.DateTimeField()),
                ("rounds_fired", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("injury_member", models.BooleanField(default=False)),
                ("injury_other", models.BooleanField(default=False)),
                ("fatality", models.BooleanField(default=False)),
                ("statement", models.CharField(max_length=1000)),
                ("created_by_id", models.UUIDField(blank=True, null=True)),
                ("created_by_username", models.CharField(blank=True, max_length=150)),
                ("outcome", models.CharField(blank=True, choices=[("within_policy", "Within Policy"), ("referred", "Referred")], max_length=14)),
                ("review_note", models.CharField(blank=True, max_length=500)),
                ("reviewed_by_username", models.CharField(blank=True, max_length=150)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("callout", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="force_reports", to="callouts.callout")),
                ("org_unit", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="organization.organizationalunit")),
                ("personnel", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="force_reports", to="personnel.personnel")),
                ("weapon", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="logistics.asset")),
            ],
            options={"db_table": "callout_force_reports", "ordering": ["-occurred_at", "id"]},
        ),
        migrations.AddIndex(model_name="forcereport", index=models.Index(fields=["org_unit", "occurred_at"], name="force_unit_time_idx")),
        migrations.AddConstraint(model_name="forcereport", constraint=models.CheckConstraint(
            condition=Q(outcome="", reviewed_at__isnull=True) | (~Q(outcome="") & Q(reviewed_at__isnull=False)), name="force_review_complete")),
    ]
