from datetime import date

from django.db import transaction
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ErrorDetail, PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts import scope
from apps.accounts.permissions import ScopedPermission
from apps.audit.services import record
from apps.core.concurrency import require_version, versioned_update
from apps.core.errors import field_error
from apps.core.params import json_body
from apps.organization.models import OrganizationalUnit
from apps.personnel import services as personnel_services
from apps.ranks.models import Rank

from . import intakes as rules
from .models import Intake, IntakeMember, TrainingSchool


def _uuid_field(data, name):
    import uuid
    try:
        return uuid.UUID(str(data.get(name)))
    except (ValueError, AttributeError, TypeError):
        raise field_error(name, "invalid_id", "Invalid identifier.")


def _date_field(data, name, required=True):
    value = data.get(name)
    if value in (None, ""):
        if required:
            raise field_error(name, "required", "Required.")
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise field_error(name, "invalid_date", "Invalid date.")


def _unit_brief(u):
    return {"id": str(u.pk), "code": u.code, "name_en": u.name_en, "name_so": u.name_so}


def _counts(intake):
    return rules.counts([rules.member_state(m.status, m.personnel.org_unit_id, intake.holding_unit_id) for m in intake.members.all()])


def intake_row(intake):
    c = _counts(intake)
    return {"id": str(intake.pk), "number": intake.number, "school": {"id": str(intake.school_id), "code": intake.school.code,
            "name_en": intake.school.name_en, "name_so": intake.school.name_so},
            "holding_unit": _unit_brief(intake.holding_unit), "start_date": intake.start_date, "end_date": intake.end_date,
            "note": intake.note, "version": intake.version, "counts": c, "status": rules.intake_status(c)}


def member_row(intake, m):
    p = m.personnel
    return {"id": str(m.pk), "personnel": str(p.pk), "full_name": p.full_name, "service_number": p.service_number or "",
            "status": m.status, "state": rules.member_state(m.status, p.org_unit_id, intake.holding_unit_id),
            "completed_on": m.completed_on, "version": m.version, "current_unit": _unit_brief(p.org_unit)}


def awaiting_posting_count(user):
    """Completed intake members still in their intake's holding unit, inside the user's training.view scope (for the morning page)."""
    q = scope.unit_scope_q(user, "training.view", "intake__holding_unit__")
    if q is None:
        return 0
    from django.db.models import F
    return IntakeMember.objects.filter(q, status="completed", personnel__org_unit_id=F("intake__holding_unit_id")).count()


class TrainingSchoolViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = TrainingSchool.objects.all()
    pagination_class = None
    permission_classes = [ScopedPermission]
    permission_map = {"list": (("training.view", "training.configure", "training.manage"), "any")}

    def list(self, request):
        return Response([{"id": str(s.pk), "code": s.code, "name_en": s.name_en, "name_so": s.name_so, "active": s.active}
                         for s in self.get_queryset()])


class IntakeViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    pagination_class = None
    permission_classes = [ScopedPermission]
    permission_map = {
        "list": ("training.view", "any"), "retrieve": ("training.view", "any"),
        "create": ("training.manage", "any"), "member_status": ("training.manage", "any"), "complete_all": ("training.manage", "any"),
    }

    def get_queryset(self):
        q = scope.unit_scope_q(self.request.user, "training.view", "holding_unit__")
        if q is None:
            return Intake.objects.none()
        return (Intake.objects.filter(q).select_related("school", "holding_unit")
                .prefetch_related("members__personnel"))

    def list(self, request, *args, **kwargs):
        return Response([intake_row(i) for i in self.get_queryset()])

    def retrieve(self, request, *args, **kwargs):
        intake = self.get_object()
        out = intake_row(intake)
        out["members"] = [member_row(intake, m) for m in intake.members.select_related("personnel__org_unit").order_by("personnel__full_name")]
        return Response(out)

    def _authorise(self, request, unit, *codes):
        for code in codes:
            if not scope.can(request.user, code, unit=unit):
                record("access.denied", request=request, outcome="denied", entity_type="intake", metadata={"permission": code})
                raise PermissionDenied("You do not have permission to do that here.", code="permission_denied")

    def create(self, request, *args, **kwargs):
        data = json_body(request)
        number = data.get("number")
        if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= 999:
            raise field_error("number", "invalid_number", "Give the intake number, 1 to 999.")
        school = TrainingSchool.objects.filter(pk=_uuid_field(data, "school"), active=True).first()
        if school is None:
            raise field_error("school", "school_not_found")
        unit = OrganizationalUnit.objects.filter(pk=_uuid_field(data, "holding_unit"), active=True).first()
        if unit is None:
            raise field_error("holding_unit", "unit_not_found")
        # Registering people is a personnel action as well as a training one: both rights are needed at the holding unit.
        self._authorise(request, unit, "training.manage", "personnel.manage")
        start, end = _date_field(data, "start_date"), _date_field(data, "end_date", required=False)
        if end and end < start:
            raise field_error("end_date", "period_invalid")
        if Intake.objects.filter(number=number).exists():
            raise field_error("number", "intake_number_taken")
        if data.get("rank"):
            rank = Rank.objects.filter(pk=_uuid_field(data, "rank")).first()
        else:  # the lowest approved, active rank of the unit's branch
            rank = Rank.objects.filter(branch_id=unit.branch_id, approval_status=Rank.Approval.APPROVED, active=True).order_by("sort_order").first()
        if rank is None:
            raise field_error("rank", "rank_not_found")
        rows, errors = rules.clean_rows(data.get("members"))
        for i, row in enumerate(rows, start=1):
            if row["service_number"] and personnel_services.service_number_taken(row["service_number"]):
                errors.append((i, "service_number", "number_taken"))
        if errors:
            raise ValidationError({"members": [ErrorDetail(f"row {n}: {field}" if n else field, code=code) for n, field, code in errors[:50]]})
        try:
            with transaction.atomic():
                intake = Intake.objects.create(number=number, school=school, holding_unit=unit, start_date=start, end_date=end,
                                               note=str(data.get("note") or "")[:300], created_by_username=request.user.username)
                for row in rows:
                    person = personnel_services.create_personnel(
                        request.user, full_name=row["full_name"], phone=row["phone"], service_number=row["service_number"],
                        org_unit=unit, rank=rank, status="active", effective_date=start, reason=f"Registered in intake {number}")
                    IntakeMember.objects.create(intake=intake, personnel=person)
                record("intake.register", request=request, entity_type="intake", entity_id=intake.pk,
                       metadata={"number": number, "school": school.code, "people": len(rows), "unit": str(unit.pk)})
        except personnel_services.RuleError as e:
            raise field_error(e.field, e.code)
        return Response(self._detail(intake.pk), status=201)

    def _detail(self, pk):
        intake = self.get_queryset().get(pk=pk)
        out = intake_row(intake)
        out["members"] = [member_row(intake, m) for m in intake.members.select_related("personnel__org_unit").order_by("personnel__full_name")]
        return out

    @action(detail=True, methods=["post"], url_path="member-status")
    def member_status(self, request, pk=None):
        intake = self.get_object()
        self._authorise(request, intake.holding_unit, "training.manage")
        data = json_body(request)
        member = intake.members.filter(pk=_uuid_field(data, "member")).first()
        if member is None:
            raise field_error("member", "member_not_found")
        status = data.get("status")
        if status not in ("completed", "failed", "withdrawn"):
            raise field_error("status", "invalid_status")
        if member.status != "in_training":
            raise field_error("status", "member_closed", "This person's training is already closed.")
        completed_on = None
        if status == "completed":
            completed_on = _date_field(data, "completed_on")
            if completed_on < intake.start_date:
                raise field_error("completed_on", "before_start")
        with transaction.atomic():
            versioned_update(member, {"status": status, "completed_on": completed_on}, require_version(data))
            record("intake.member_status", request=request, entity_type="intake", entity_id=intake.pk,
                   metadata={"status": status, "person": str(member.personnel_id)})
        return Response(self._detail(intake.pk))

    @action(detail=True, methods=["post"], url_path="complete-all")
    def complete_all(self, request, pk=None):
        intake = self.get_object()
        self._authorise(request, intake.holding_unit, "training.manage")
        data = json_body(request)
        day = _date_field(data, "completed_on")
        if day < intake.start_date:
            raise field_error("completed_on", "before_start")
        with transaction.atomic():
            n = IntakeMember.objects.filter(intake=intake, status="in_training").update(status="completed", completed_on=day)
            record("intake.complete_all", request=request, entity_type="intake", entity_id=intake.pk, metadata={"people": n})
        return Response(self._detail(intake.pk))
