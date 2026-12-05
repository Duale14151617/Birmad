import uuid
from datetime import timedelta

from django.db import transaction
from django.http import Http404
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts import scope
from apps.accounts.permissions import ScopedPermission
from apps.audit.services import record, record_read
from apps.core.concurrency import require_version, versioned_update
from apps.core.errors import field_error
from apps.core.params import json_body, uuid_param
from apps.personnel.models import Personnel

from . import force_logic as fl
from .models import CallOut, ForceReport
from .views import _when


def _uuid(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def out(f):
    return {"id": str(f.pk), "kind": f.kind, "occurred_at": f.occurred_at, "rounds_fired": f.rounds_fired,
            "unit": {"id": str(f.org_unit_id), "code": f.org_unit.code, "name_en": f.org_unit.name_en, "name_so": f.org_unit.name_so},
            "member": {"id": str(f.personnel_id), "name": f.personnel.full_name, "service_number": f.personnel.service_number},
            "callout": None if f.callout_id is None else {"id": str(f.callout_id), "reference": f.callout.reference},
            "weapon": None if f.weapon_id is None else {"id": str(f.weapon_id), "identifier": f.weapon.identifier},
            "injury_member": f.injury_member, "injury_other": f.injury_other, "fatality": f.fatality, "statement": f.statement,
            "created_by": f.created_by_username, "status": "reviewed" if f.reviewed_at else "submitted", "outcome": f.outcome,
            "review_note": f.review_note, "reviewed_by": f.reviewed_by_username, "reviewed_at": f.reviewed_at, "version": f.version}


def awaiting_review_count(user, unit):
    """Unreviewed force reports in a unit or below that this user could review, for the morning page; None if they cannot review any."""
    if not scope.can(user, "force.review", unit=unit):
        return None
    q = scope.unit_scope_q(user, "force.review", "org_unit__")
    if q is None:
        return None
    return ForceReport.objects.filter(q, org_unit__path__startswith=unit.path, reviewed_at__isnull=True).count()


class ForceReportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    pagination_class = None
    permission_classes = [ScopedPermission]
    permission_map = {"list": ("force.view", "any"), "retrieve": ("force.view", "any"), "create": ("force.report", "any"), "review": ("force.review", "any")}

    def get_queryset(self):
        q = scope.unit_scope_q(self.request.user, "force.view", "org_unit__")
        if q is None:
            return ForceReport.objects.none()
        qs = ForceReport.objects.filter(q).select_related("org_unit", "personnel", "callout", "weapon")
        if self.request.query_params.get("pending") == "1":
            qs = qs.filter(reviewed_at__isnull=True)
        member = uuid_param(self.request, "member")
        if member:
            qs = qs.filter(personnel_id=member)
        return qs

    def list(self, request, *args, **kwargs):
        rows = list(self.get_queryset()[:200])
        record_read(request, "force.list", entity_type="force_report", count=len(rows))
        return Response({"results": [out(f) for f in rows]})

    def retrieve(self, request, *args, **kwargs):
        f = self.get_object()
        record_read(request, "force.view", entity_type="force_report", entity_id=f.pk, org_unit=f.org_unit)
        return Response(out(f))

    def create(self, request, *args, **kwargs):
        d = json_body(request)
        pid = _uuid(d.get("personnel"))
        person = Personnel.objects.select_related("org_unit").filter(pk=pid).first() if pid else None
        if person is None:
            raise field_error("personnel", "not_found", "Choose the member.")
        if not scope.can(request.user, "force.report", unit=person.org_unit):
            record("access.denied", request=request, outcome="denied", entity_type="force_report", metadata={"permission": "force.report"})
            raise PermissionDenied("You do not have permission to do that here.", code="permission_denied")
        kind = d.get("kind")
        rounds = d.get("rounds_fired")
        if rounds is not None and (not isinstance(rounds, int) or isinstance(rounds, bool)):
            raise field_error("rounds_fired", "invalid_number")
        flags = {n: d.get(n, False) for n in ("injury_member", "injury_other", "fatality")}
        if not all(isinstance(v, bool) for v in flags.values()):
            raise field_error("injury_member", "invalid")
        statement = str(d.get("statement") or "").strip()
        if len(statement) > 1000:
            raise field_error("statement", "too_long", "At most 1000 characters.")
        bad = fl.check_report(kind, rounds, flags["fatality"], flags["injury_member"], flags["injury_other"], statement)
        if bad:
            raise field_error(*bad)
        occurred = _when(d, "occurred_at", required=True)
        if occurred > timezone.now() + timedelta(minutes=5):
            raise field_error("occurred_at", "in_future")
        callout = None
        if d.get("callout") not in (None, ""):
            cid = _uuid(d.get("callout"))
            callout = CallOut.objects.select_related("org_unit").filter(pk=cid).first() if cid else None
            if callout is None or not scope.can(request.user, "callouts.view", unit=callout.org_unit):
                raise field_error("callout", "not_found", "That call-out was not found.")
        weapon = None
        if d.get("weapon") not in (None, ""):
            from apps.weapons.models import WeaponCustody
            wid = _uuid(d.get("weapon"))
            held = WeaponCustody.objects.select_related("asset").filter(asset_id=wid, personnel=person) if wid else WeaponCustody.objects.none()
            held = [h for h in held if fl.holding_covers(h.issued_at, h.returned_at, occurred)]
            if not held:
                raise field_error("weapon", "not_issued_to_member", "That weapon was not issued to this member at that time.")
            weapon = held[0].asset
        with transaction.atomic():
            f = ForceReport.objects.create(org_unit=person.org_unit, personnel=person, callout=callout, weapon=weapon, kind=kind, occurred_at=occurred,
                                           rounds_fired=rounds, statement=statement, created_by_id=request.user.pk,
                                           created_by_username=request.user.username, **flags)
            record("force.create", request=request, entity_type="force_report", entity_id=f.pk, metadata={"unit": person.org_unit.code, "kind": kind})
        return Response(out(ForceReport.objects.select_related("org_unit", "personnel", "callout", "weapon").get(pk=f.pk)), status=201)

    @action(detail=True, methods=["post"], url_path="review")
    def review(self, request, pk=None):
        """{outcome: within_policy|referred, note?, version}. Once, by someone who is neither the reporter nor the member."""
        d = json_body(request)
        with transaction.atomic():
            f = ForceReport.objects.select_for_update().select_related("org_unit", "personnel").filter(pk=pk).first()
            if f is None or not scope.can(request.user, "force.view", unit=f.org_unit):
                raise Http404
            if not scope.can(request.user, "force.review", unit=f.org_unit):
                record("access.denied", request=request, outcome="denied", entity_type="force_report", entity_id=f.pk, metadata={"permission": "force.review"})
                raise PermissionDenied("You do not have permission to do that here.", code="permission_denied")
            if f.reviewed_at is not None:
                raise field_error("non_field_errors", "already_reviewed", "This report has already been reviewed.")
            note = str(d.get("note") or "").strip()
            if len(note) > 500:
                raise field_error("note", "too_long", "At most 500 characters.")
            bad = fl.check_review(d.get("outcome"), note, request.user.pk, f.created_by_id, f.personnel.account_id)
            if bad:
                raise field_error(*bad)
            versioned_update(f, {"outcome": d["outcome"], "review_note": note, "reviewed_by_username": request.user.username, "reviewed_at": timezone.now()},
                             require_version(d))
            record("force.review", request=request, entity_type="force_report", entity_id=f.pk, metadata={"outcome": d["outcome"]})
        return Response(out(ForceReport.objects.select_related("org_unit", "personnel", "callout", "weapon").get(pk=f.pk)))
