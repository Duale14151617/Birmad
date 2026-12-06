from django.http import HttpResponse
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import scope
from apps.audit.services import record_read
from apps.core.errors import field_error
from apps.core.negotiation import IgnoreNegotiation
from apps.core.params import uuid_param
from apps.organization.models import OrganizationalUnit

from . import command_report as cr
from . import command_report_logic as cl


def _default_unit(request):
    own = getattr(getattr(request.user, "personnel_record", None), "org_unit", None)
    return (own or OrganizationalUnit.objects.filter(code="BIRMAD-HQ").first() or OrganizationalUnit.objects.filter(level="headquarters").first())


def _resolve(request):
    unit_id = uuid_param(request, "org_unit")
    unit = OrganizationalUnit.objects.filter(pk=unit_id).first() if unit_id else _default_unit(request)
    if unit is None:
        raise field_error("org_unit", "required", "Choose a unit.")
    if not scope.can(request.user, "commandreport.view", unit=unit):
        raise field_error("org_unit", "out_of_scope", "That unit is outside your scope.")
    try:
        week_ending = cl.parse_day(request.query_params.get("week_ending"), timezone.localdate())
    except ValueError as e:
        raise field_error("week_ending", "invalid_date", str(e))
    return unit, week_ending


class CommandReportView(APIView):
    """GET ?org_unit=<id>&week_ending=YYYY-MM-DD: the weekly command report as sections of counts (for the screen)."""

    def get(self, request):
        unit, week_ending = _resolve(request)
        sections = cr.build(request.user, unit, week_ending)
        d0, d1 = cl.week_bounds(week_ending)
        record_read(request, "command_report.read", entity_type="command_report", org_unit=unit, count=len(sections))
        return Response({"unit": {"id": str(unit.pk), "code": unit.code, "name_en": unit.name_en, "name_so": unit.name_so},
                         "from": d0.isoformat(), "to": d1.isoformat(), "sections": sections})


class CommandReportPdfView(APIView):
    """The same report as a PDF download."""

    content_negotiation_class = IgnoreNegotiation

    def get(self, request):
        unit, week_ending = _resolve(request)
        pdf = cr.render_pdf(request.user, unit, week_ending)
        record_read(request, "command_report.pdf", entity_type="command_report", org_unit=unit, count=1)
        resp = HttpResponse(pdf, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{cr.filename(unit, week_ending)}"'
        resp["Cache-Control"] = "private, no-store"
        resp["X-Content-Type-Options"] = "nosniff"
        return resp
