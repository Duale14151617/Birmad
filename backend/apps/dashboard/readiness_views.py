"""GET /api/v1/readiness/?org_unit=<id>: who is on duty right now and who is armed, per unit under the chosen unit. Read-only; audited.

Default unit: the caller's own unit, else the Birmad battalion command, else the system headquarters. Needs `readiness.view` for the unit (a counts-only right, so a
command login can see readiness without seeing the roster or the weapon register). Counts only: no names or serial numbers. The shift in force comes from the roster for the current local
time (day 06:00 to 18:00, night the rest; a night shift belongs to the date it started)."""
from django.conf import settings
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import scope
from apps.audit.services import record_read
from apps.core.errors import field_error
from apps.core.params import uuid_param
from apps.leave.models import RosterShift
from apps.organization.models import OrganizationalUnit
from apps.personnel.models import Personnel
from apps.personnel.services import NOT_SERVING

from . import readiness_logic as logic


def _default_unit(request):
    own = getattr(getattr(request.user, "personnel_record", None), "org_unit", None)
    return (own or OrganizationalUnit.objects.filter(code="BIRMAD-HQ").first()
            or OrganizationalUnit.objects.filter(level="headquarters").first())


def build(user, unit, now=None):
    now = timezone.localtime(now or timezone.now())
    start, end = getattr(settings, "READINESS_DAY_START_HOUR", logic.DAY_START_HOUR), getattr(settings, "READINESS_DAY_END_HOUR", logic.DAY_END_HOUR)
    duty_date, shift = logic.current_shift(now, start, end)
    children = list(OrganizationalUnit.objects.filter(parent=unit, active=True).order_by("code"))
    people = list(Personnel.objects.filter(org_unit__path__startswith=unit.path).exclude(status__in=NOT_SERVING).values_list("id", "org_unit__path"))

    def group_of(path):
        for c in children:
            if path.startswith(c.path):
                return str(c.pk)
        return "self"
    grouped = [(pid, group_of(path)) for pid, path in people]
    rows = RosterShift.objects.filter(org_unit__path__startswith=unit.path, duty_date__in={duty_date, now.date()}).values_list("personnel_id", "duty_date", "shift")
    shift_now = {pid: s for pid, d, s in rows if d == duty_date and s in ("day", "night")}
    standby = {pid for pid, d, s in rows if d == now.date() and s == "standby"}
    from apps.weapons.models import WeaponCustody
    armed = set(WeaponCustody.objects.filter(returned_at__isnull=True, personnel__org_unit__path__startswith=unit.path).values_list("personnel_id", flat=True))
    t = logic.tally(grouped, shift_now, standby, armed)
    by_id = {str(c.pk): c for c in children}
    out_rows = []
    for key, counts in t.items():
        c = by_id.get(key)
        out_rows.append({"unit": ({"id": str(c.pk), "code": c.code, "name_en": c.name_en, "name_so": c.name_so} if c else
                                 {"id": str(unit.pk), "code": unit.code, "name_en": unit.name_en, "name_so": unit.name_so}),
                         "directly_in_unit": c is None, **counts})
    out_rows.sort(key=lambda r: (r["directly_in_unit"], r["unit"]["code"]))
    totals = logic.total(t.values())
    return {"unit": {"id": str(unit.pk), "code": unit.code, "name_en": unit.name_en, "name_so": unit.name_so},
            "as_of": now.isoformat(), "shift": shift, "duty_date": duty_date.isoformat(), "day_hours": [start, end],
            "rows": out_rows, "totals": totals}


class ReadinessView(APIView):
    def get(self, request):
        unit_id = uuid_param(request, "org_unit")
        unit = OrganizationalUnit.objects.filter(pk=unit_id).first() if unit_id else _default_unit(request)
        if unit is None:
            raise field_error("org_unit", "required", "Choose a unit.")
        if not scope.can(request.user, "readiness.view", unit=unit):
            raise field_error("org_unit", "out_of_scope", "That unit is outside your scope.")
        data = build(request.user, unit)
        record_read(request, "dashboard.read_readiness", entity_type="dashboard_readiness", org_unit=unit, count=data["totals"]["serving"])
        return Response(data)
