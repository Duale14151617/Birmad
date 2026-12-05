import uuid

from django.db import models
from django.db.models import F, Q


class CallOut(models.Model):
    """One dispatch of a unit to an incident (for Birmad, typically a 911 call): when it was received, when the unit moved, when it arrived, when it
    closed, and the outcome. Counts and times only: no names of members of the public, and no free-form personal details."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    org_unit = models.ForeignKey("organization.OrganizationalUnit", on_delete=models.PROTECT, related_name="+")
    reference = models.CharField(max_length=40, blank=True)  # the call or case number from the dispatch centre
    category = models.CharField(max_length=60, blank=True)
    location = models.CharField(max_length=200, blank=True)
    summary = models.CharField(max_length=500, blank=True)
    received_at = models.DateTimeField()
    responded_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    members_sent = models.PositiveSmallIntegerField(null=True, blank=True)
    outcome = models.CharField(max_length=300, blank=True)
    created_by_username = models.CharField(max_length=150, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "callouts"
        ordering = ["-received_at", "id"]
        indexes = [models.Index(fields=["org_unit", "received_at"], name="callout_unit_received_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(responded_at__isnull=True) | Q(responded_at__gte=F("received_at")), name="callout_responded_after_received"),
            models.CheckConstraint(condition=Q(arrived_at__isnull=True) | Q(responded_at__isnull=False), name="callout_arrived_needs_responded"),
            models.CheckConstraint(condition=Q(closed_at__isnull=True) | Q(arrived_at__isnull=False), name="callout_closed_needs_arrived"),
        ]


class DispatchSender(models.Model):
    """A phone registered as the 911 dispatch centre, the only kind of number that may log a call-out by SMS (the CALL code). Kept apart from
    the strength-report senders so a post phone can never log a call-out. Switched off, never deleted."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone_key = models.CharField(max_length=20)  # digits only, as the gateway sends it
    label = models.CharField(max_length=100, blank=True)
    active = models.BooleanField(default=True)
    created_by_username = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    switched_off_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "callout_dispatch_senders"
        ordering = ["label", "phone_key"]
        constraints = [models.UniqueConstraint(fields=["phone_key"], condition=Q(active=True), name="dispatch_one_active_sender_per_phone")]


class ForceReport(models.Model):
    """A report each time a member discharges a weapon or uses force. About one member (whose unit is the report's unit), optionally tied to a
    call-out and to the weapon, which must have been issued to that member. Reviewed once, by someone who is neither the reporter nor the member."""

    class Kind(models.TextChoices):
        DISCHARGE_OPERATIONAL = "discharge_operational"
        DISCHARGE_WARNING = "discharge_warning"
        DISCHARGE_ACCIDENTAL = "discharge_accidental"
        FORCE_PHYSICAL = "force_physical"
        FORCE_OTHER = "force_other"

    class Outcome(models.TextChoices):
        WITHIN_POLICY = "within_policy"
        REFERRED = "referred"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    org_unit = models.ForeignKey("organization.OrganizationalUnit", on_delete=models.PROTECT, related_name="+")
    personnel = models.ForeignKey("personnel.Personnel", on_delete=models.PROTECT, related_name="force_reports")
    callout = models.ForeignKey(CallOut, null=True, blank=True, on_delete=models.PROTECT, related_name="force_reports")
    weapon = models.ForeignKey("logistics.Asset", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=24, choices=Kind.choices)
    occurred_at = models.DateTimeField()
    rounds_fired = models.PositiveSmallIntegerField(null=True, blank=True)
    injury_member = models.BooleanField(default=False)
    injury_other = models.BooleanField(default=False)
    fatality = models.BooleanField(default=False)
    statement = models.CharField(max_length=1000)
    created_by_id = models.UUIDField(null=True, blank=True)
    created_by_username = models.CharField(max_length=150, blank=True)
    outcome = models.CharField(max_length=14, choices=Outcome.choices, blank=True)
    review_note = models.CharField(max_length=500, blank=True)
    reviewed_by_username = models.CharField(max_length=150, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "callout_force_reports"
        ordering = ["-occurred_at", "id"]
        indexes = [models.Index(fields=["org_unit", "occurred_at"], name="force_unit_time_idx")]
        constraints = [models.CheckConstraint(
            condition=(Q(outcome="", reviewed_at__isnull=True) | (~Q(outcome="") & Q(reviewed_at__isnull=False))), name="force_review_complete")]


class PublicComplaint(models.Model):
    """A complaint from the public about the force, kept as counts and outcomes only. By design there is NO field for the complainant's name, phone,
    ID or any free text (free text invites names), and none about the member complained of. What is kept: the unit, how and when it arrived,
    what kind it was, and how it ended."""

    class Channel(models.TextChoices):
        IN_PERSON = "in_person"
        PHONE = "phone"
        LETTER = "letter"
        SMS = "sms"
        OTHER = "other"

    class Category(models.TextChoices):
        CONDUCT = "conduct"
        FORCE = "force"
        PROPERTY = "property"
        DELAY = "delay"
        CORRUPTION = "corruption"
        OTHER = "other"

    class Outcome(models.TextChoices):
        SUBSTANTIATED = "substantiated"
        NOT_SUBSTANTIATED = "not_substantiated"
        RESOLVED = "resolved"
        REFERRED = "referred"
        WITHDRAWN = "withdrawn"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    org_unit = models.ForeignKey("organization.OrganizationalUnit", on_delete=models.PROTECT, related_name="+")
    received_on = models.DateField()
    channel = models.CharField(max_length=12, choices=Channel.choices)
    category = models.CharField(max_length=12, choices=Category.choices)
    outcome = models.CharField(max_length=20, choices=Outcome.choices, blank=True)
    closed_on = models.DateField(null=True, blank=True)
    created_by_username = models.CharField(max_length=150, blank=True)
    closed_by_username = models.CharField(max_length=150, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "callout_public_complaints"
        ordering = ["-received_on", "id"]
        indexes = [models.Index(fields=["org_unit", "received_on"], name="complaint_unit_date_idx")]
        constraints = [models.CheckConstraint(
            condition=(Q(outcome="", closed_on__isnull=True) | (~Q(outcome="") & Q(closed_on__isnull=False))), name="complaint_close_complete")]
