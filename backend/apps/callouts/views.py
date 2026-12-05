import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts import scope
from apps.accounts.permissions import ScopedPermission
from apps.audit.services import record
from apps.core.concurrency import require_version, versioned_update
from apps.core.errors import field_error
from apps.core.exceptions import VersionConflict
from apps.core.params import json_body, uuid_param
from apps.organization.models import OrganizationalUnit

from . import logic
from .models import CallOut, DispatchSender

TIMES = ("received_at", "responded_at", "arrived_at", "closed_at")


def _when(data, name, required=False):
    value = data.get(name)
    if value in (None, ""):
        if required:
            raise field_error(name, "required", "Required.")
        return None
    dt = parse_datetime(str(value)) if isinstance(value, str) else None
    if dt is None:
        raise field_error(name, "invalid_datetime", "Invalid date and time.")
    return timezone.make_aware(dt) if timezone.is_naive(dt) else dt


def row(c):
    return {"id": str(c.pk), "unit": {"id": str(c.org_unit_id), "code": c.org_unit.code, "name_en": c.org_unit.name_en, "name_so": c.org_unit.name_so},
            "reference": c.reference, "category": c.category, "location": c.location, "summary": c.summary,
            "received_at": c.received_at, "responded_at": c.responded_at, "arrived_at": c.arrived_at, "closed_at": c.closed_at,
            "members_sent": c.members_sent, "outcome": c.outcome, "version": c.version, "by_sms": c.created_by_username.startswith("sms:"),
            "minutes_to_respond": logic.minutes(c.received_at, c.responded_at), "minutes_to_arrive": logic.minutes(c.received_at, c.arrived_at)}


def _text(data, name, size):
    value = str(data.get(name) or "").strip()
    if len(value) > size:
        raise field_error(name, "too_long", f"At most {size} characters.")
    return value


def open_count(user, unit):
    """Open call-outs in a unit or below, for the morning page; None if the caller may not see them."""
    if not scope.can(user, "callouts.view", unit=unit):
        return None
    return CallOut.objects.filter(org_unit__path__startswith=unit.path, closed_at__isnull=True).count()


class CallOutViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    pagination_class = None
    permission_classes = [ScopedPermission]
    permission_map = {"list": ("callouts.view", "any"), "retrieve": ("callouts.view", "any"), "create": ("callouts.manage", "any"),
                      "update_times": ("callouts.manage", "any"), "senders": ("callouts.manage", "any"),
                      "sender_add": ("callouts.manage", "any"), "sender_off": ("callouts.manage", "any")}

    def get_queryset(self):
        q = scope.unit_scope_q(self.request.user, "callouts.view", "org_unit__")
        if q is None:
            return CallOut.objects.none()
        qs = CallOut.objects.filter(q).select_related("org_unit")
        unit_id = uuid_param(self.request, "org_unit")
        if unit_id:
            unit = OrganizationalUnit.objects.filter(pk=unit_id).first()
            qs = qs.filter(org_unit__path__startswith=unit.path) if unit else qs.none()
        if self.request.query_params.get("open") == "1":
            qs = qs.filter(closed_at__isnull=True)
        return qs

    def list(self, request, *args, **kwargs):
        rows = list(self.get_queryset()[:200])
        return Response({"results": [row(c) for c in rows],
                         "summary": logic.summary([{k: getattr(c, k) for k in TIMES} for c in rows])})

    def retrieve(self, request, *args, **kwargs):
        return Response(row(self.get_object()))

    def _authorise(self, request, unit):
        if not scope.can(request.user, "callouts.manage", unit=unit):
            record("access.denied", request=request, outcome="denied", entity_type="callout", metadata={"permission": "callouts.manage"})
            raise PermissionDenied("You do not have permission to do that here.", code="permission_denied")

    def create(self, request, *args, **kwargs):
        data = json_body(request)
        try:
            unit = OrganizationalUnit.objects.filter(pk=uuid.UUID(str(data.get("org_unit"))), active=True).first()
        except ValueError:
            unit = None
        if unit is None:
            raise field_error("org_unit", "unit_not_found")
        self._authorise(request, unit)
        times = {name: _when(data, name, required=(name == "received_at")) for name in TIMES}
        if times["received_at"] > timezone.now() + timedelta(minutes=5):
            raise field_error("received_at", "in_future")
        err = logic.check_times(times)
        if err:
            raise field_error(err.split("_needs_")[0].split("_before_")[0], err)
        sent = data.get("members_sent")
        if sent is not None and (not isinstance(sent, int) or isinstance(sent, bool) or not 0 <= sent <= 500):
            raise field_error("members_sent", "invalid_number")
        with transaction.atomic():
            c = CallOut.objects.create(org_unit=unit, reference=_text(data, "reference", 40), category=_text(data, "category", 60),
                                       location=_text(data, "location", 200), summary=_text(data, "summary", 500), members_sent=sent,
                                       outcome=_text(data, "outcome", 300), created_by_username=request.user.username, **times)
            record("callout.create", request=request, entity_type="callout", entity_id=c.pk, metadata={"unit": unit.code})
        return Response(row(CallOut.objects.select_related("org_unit").get(pk=c.pk)), status=201)

    @action(detail=True, methods=["post"], url_path="times")
    def update_times(self, request, pk=None):
        """Record the next step (moved, arrived, closed) and the outcome. Earlier steps cannot be rewritten here."""
        c = self.get_object()
        self._authorise(request, c.org_unit)
        data = json_body(request)
        changes = {}
        for name in TIMES[1:]:
            if data.get(name) not in (None, ""):
                if getattr(c, name) is not None:
                    raise field_error(name, "already_recorded", "This step is already recorded.")
                changes[name] = _when(data, name)
        merged = {name: changes.get(name, getattr(c, name)) for name in TIMES}
        err = logic.check_times(merged)
        if err:
            raise field_error(err.split("_needs_")[0].split("_before_")[0], err)
        if merged["closed_at"] and merged["closed_at"] > timezone.now() + timedelta(minutes=5):
            raise field_error("closed_at", "in_future")
        if "outcome" in data:
            changes["outcome"] = _text(data, "outcome", 300)
        if "members_sent" in data:
            sent = data["members_sent"]
            if sent is not None and (not isinstance(sent, int) or isinstance(sent, bool) or not 0 <= sent <= 500):
                raise field_error("members_sent", "invalid_number")
            changes["members_sent"] = sent
        if not changes:
            raise field_error("non_field_errors", "nothing_to_change", "Nothing to change.")
        with transaction.atomic():
            versioned_update(c, changes, require_version(data))
            record("callout.update", request=request, entity_type="callout", entity_id=c.pk, metadata={"fields": sorted(changes)})
        return Response(row(CallOut.objects.select_related("org_unit").get(pk=c.pk)))


    # Dispatch centre numbers. Battalion-wide, so managed only by someone whose call-out right covers the top unit.
    def _top(self):
        return OrganizationalUnit.objects.filter(code="BIRMAD-HQ").first() or OrganizationalUnit.objects.filter(parent__isnull=True).order_by("code").first()

    def _may_manage_senders(self, request):
        top = self._top()
        if top is None or not scope.can(request.user, "callouts.manage", unit=top):
            raise PermissionDenied("You do not have permission to do that here.", code="permission_denied")

    @staticmethod
    def _sender_out(s):
        return {"id": str(s.pk), "phone": "*" * max(0, len(s.phone_key) - 4) + s.phone_key[-4:], "label": s.label, "active": s.active,
                "created_by": s.created_by_username, "created_at": s.created_at, "switched_off_at": s.switched_off_at, "version": s.version}

    @action(detail=False, methods=["get"], url_path="senders")
    def senders(self, request):
        self._may_manage_senders(request)
        return Response({"results": [self._sender_out(s) for s in DispatchSender.objects.order_by("-active", "label")[:100]]})

    @action(detail=False, methods=["post"], url_path="senders/add")
    def sender_add(self, request):
        """{phone, label?}: registers a number that may log call-outs by SMS (the CALL code). Only the last four digits are shown back."""
        self._may_manage_senders(request)
        from apps.sms.commands import normalise
        d = json_body(request)
        key = normalise(d.get("phone"))
        if len(key) < 9:
            raise field_error("phone", "invalid", "Enter the full phone number with country code.")
        try:
            with transaction.atomic():
                s = DispatchSender.objects.create(phone_key=key, label=_text(d, "label", 100), created_by_username=request.user.username)
        except IntegrityError:
            raise field_error("phone", "in_use", "That phone is already registered.")
        record("callout.sender_add", request=request, entity_type="dispatch_sender", entity_id=s.pk)
        return Response(self._sender_out(s), status=201)

    @action(detail=True, methods=["post"], url_path="senders/off")
    def sender_off(self, request, pk=None):
        self._may_manage_senders(request)
        d = json_body(request)
        with transaction.atomic():
            s = DispatchSender.objects.select_for_update().filter(pk=pk).first()
            if s is None:
                raise Http404
            if s.version != require_version(d):
                raise VersionConflict()
            if s.active:
                s.active, s.switched_off_at, s.version = False, timezone.now(), s.version + 1
                s.save()
                record("callout.sender_off", request=request, entity_type="dispatch_sender", entity_id=s.pk)
        return Response(self._sender_out(s))
