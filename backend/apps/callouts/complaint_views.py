import uuid
from datetime import timedelta

from django.db import transaction
from django.http import Http404
from django.utils import timezone
from django.utils.dateparse import parse_date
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
from apps.organization.models import OrganizationalUnit

from . import complaint_logic as cl
from .models import PublicComplaint


def _date(d, name):
    v = parse_date(str(d.get(name) or ""))
    if v is None:
        raise field_error(name, "invalid_date", "Invalid date.")
    return v


def out(c):
    return {"id": str(c.pk), "unit": {"id": str(c.org_unit_id), "code": c.org_unit.code, "name_en": c.org_unit.name_en, "name_so": c.org_unit.name_so},
            "received_on": c.received_on, "channel": c.channel, "category": c.category, "outcome": c.outcome, "closed_on": c.closed_on,
            "status": "closed" if c.outcome else "open", "version": c.version}


class PublicComplaintViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    pagination_class = None
    permission_classes = [ScopedPermission]
    permission_map = {"list": ("complaints.view", "any"), "create": ("complaints.manage", "any"), "close": ("complaints.manage", "any")}

    def get_queryset(self):
        q = scope.unit_scope_q(self.request.user, "complaints.view", "org_unit__")
        if q is None:
            return PublicComplaint.objects.none()
        qs = PublicComplaint.objects.filter(q).select_related("org_unit")
        unit_id = uuid_param(self.request, "org_unit")
        if unit_id:
            unit = OrganizationalUnit.objects.filter(pk=unit_id).first()
            qs = qs.filter(org_unit__path__startswith=unit.path) if unit else qs.none()
        if self.request.query_params.get("open") == "1":
            qs = qs.filter(outcome="")
        return qs

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        rows = list(qs[:300])
        record_read(request, "complaints.list", entity_type="public_complaint", count=len(rows))
        summary = cl.tally([{"category": c.category, "outcome": c.outcome, "received_on": c.received_on, "closed_on": c.closed_on} for c in qs[:5000]])
        return Response({"results": [out(c) for c in rows], "summary": summary})

    def create(self, request, *args, **kwargs):
        d = json_body(request)
        try:
            unit = OrganizationalUnit.objects.filter(pk=uuid.UUID(str(d.get("org_unit"))), active=True).first()
        except ValueError:
            unit = None
        if unit is None:
            raise field_error("org_unit", "unit_not_found")
        if not scope.can(request.user, "complaints.manage", unit=unit):
            record("access.denied", request=request, outcome="denied", entity_type="public_complaint", metadata={"permission": "complaints.manage"})
            raise PermissionDenied("You do not have permission to do that here.", code="permission_denied")
        bad = cl.check_new(d.get("channel"), d.get("category"))
        if bad:
            raise field_error(*bad)
        received = _date(d, "received_on")
        if received > timezone.localdate() + timedelta(days=1):
            raise field_error("received_on", "in_future")
        with transaction.atomic():
            c = PublicComplaint.objects.create(org_unit=unit, received_on=received, channel=d["channel"], category=d["category"],
                                               created_by_username=request.user.username)
            record("complaint.create", request=request, entity_type="public_complaint", entity_id=c.pk, metadata={"unit": unit.code, "category": c.category})
        return Response(out(PublicComplaint.objects.select_related("org_unit").get(pk=c.pk)), status=201)

    @action(detail=True, methods=["post"], url_path="close")
    def close(self, request, pk=None):
        """{outcome, closed_on?, version}. Closing is once; a wrong outcome is corrected by someone with the right, through the audit trail, not here."""
        d = json_body(request)
        with transaction.atomic():
            c = PublicComplaint.objects.select_for_update().select_related("org_unit").filter(pk=pk).first()
            if c is None or not scope.can(request.user, "complaints.view", unit=c.org_unit):
                raise Http404
            if not scope.can(request.user, "complaints.manage", unit=c.org_unit):
                raise PermissionDenied("You do not have permission to do that here.", code="permission_denied")
            if c.outcome:
                raise field_error("non_field_errors", "already_closed", "This complaint is already closed.")
            closed = _date(d, "closed_on") if d.get("closed_on") else timezone.localdate()
            bad = cl.check_close(d.get("outcome"), c.received_on, closed)
            if bad:
                raise field_error(*bad)
            versioned_update(c, {"outcome": d["outcome"], "closed_on": closed, "closed_by_username": request.user.username}, require_version(d))
            record("complaint.close", request=request, entity_type="public_complaint", entity_id=c.pk, metadata={"outcome": d["outcome"]})
        return Response(out(PublicComplaint.objects.select_related("org_unit").get(pk=c.pk)))
