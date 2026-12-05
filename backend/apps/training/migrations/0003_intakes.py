import uuid

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F, Q


class Migration(migrations.Migration):
    dependencies = [
        ("organization", "0015_remove_stray_draft_structure_change"),
        ("personnel", "0012_strength_snapshot"),
        ("training", "0002_qualifications"),
    ]

    operations = [
        migrations.CreateModel(
            name="TrainingSchool",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=30, unique=True)),
                ("name_en", models.CharField(max_length=150)),
                ("name_so", models.CharField(blank=True, max_length=150)),
                ("active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"db_table": "training_schools", "ordering": ["code"]},
        ),
        migrations.CreateModel(
            name="Intake",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("number", models.PositiveSmallIntegerField(unique=True)),
                ("start_date", models.DateField()),
                ("end_date", models.DateField(blank=True, null=True)),
                ("note", models.CharField(blank=True, max_length=300)),
                ("created_by_username", models.CharField(blank=True, max_length=150)),
                ("version", models.PositiveIntegerField(default=1)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("holding_unit", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="organization.organizationalunit")),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="intakes", to="training.trainingschool")),
            ],
            options={"db_table": "training_intakes", "ordering": ["-number"]},
        ),
        migrations.AddConstraint(
            model_name="intake",
            constraint=models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")), name="intake_dates_valid"),
        ),
        migrations.CreateModel(
            name="IntakeMember",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("status", models.CharField(choices=[("in_training", "In Training"), ("completed", "Completed"), ("failed", "Failed"), ("withdrawn", "Withdrawn")], db_index=True, default="in_training", max_length=12)),
                ("completed_on", models.DateField(blank=True, null=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("intake", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="members", to="training.intake")),
                ("personnel", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="intake_membership", to="personnel.personnel")),
            ],
            options={"db_table": "training_intake_members", "ordering": ["intake_id", "personnel_id"]},
        ),
        migrations.AddConstraint(
            model_name="intakemember",
            constraint=models.CheckConstraint(
                condition=Q(status="completed", completed_on__isnull=False) | (~Q(status="completed") & Q(completed_on__isnull=True)),
                name="intakemember_completed_has_date"),
        ),
    ]
