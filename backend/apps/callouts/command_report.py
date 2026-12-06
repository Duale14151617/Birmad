"""The weekly command report: one short PDF for the Police Command on a unit and everything below it. Readiness now, the week's call-outs and
response times, use-of-force reports, and public-complaint outcomes. Counts only: no names, service numbers, serial numbers or complainants, so
a printed or emailed copy can go to a commander with no login. Needs `commandreport.view` for the unit."""
from collections import Counter
from datetime import datetime, time

from django.conf import settings
from django.utils import timezone

from apps.core.pdf import build_pdf
from apps.dashboard import readiness_views

from . import command_report_logic as cl
from . import logic
from .models import CallOut, ForceReport, PublicComplaint


def _bounds(d0, d1):
    tz = timezone.get_current_timezone()
    return timezone.make_aware(datetime.combine(d0, time.min), tz), timezone.make_aware(datetime.combine(d1, time.max), tz)


def build(user, unit, week_ending):
    d0, d1 = cl.week_bounds(week_ending)
    start, end = _bounds(d0, d1)
    path = unit.path

    r = readiness_views.build(user, unit)["totals"]
    readiness = {"heading": "Readiness now", "note": "As at the time this report was made.", "rows": [
        ["Serving", str(r["serving"])], ["On duty now", str(r["on_duty"])], ["Of those, armed", str(r["armed_on_duty"])],
        ["On standby", str(r["standby"])], ["Not on shift", str(r["not_on_shift"])], ["Weapon out while its holder is off shift", str(r["armed_not_on_duty"])]]}

    calls = list(CallOut.objects.filter(org_unit__path__startswith=path, received_at__range=(start, end))
                 .values("received_at", "responded_at", "arrived_at", "closed_at", "category"))
    s = logic.summary(calls)
    cats = Counter((c["category"] or "unspecified") for c in calls)
    callouts = [{"heading": "Call-outs this week", "rows": [
        ["Call-outs received", str(s["total"])], ["Still open", str(s["open"])],
        ["Median time from the call to moving", cl.minutes_text(s["median_minutes_to_respond"])],
        ["Median time from the call to arriving", cl.minutes_text(s["median_minutes_to_arrive"])]]}]
    if cats:
        callouts.append({"heading": "Call-outs by kind", "columns": ["Kind", "Call-outs"],
                         "rows": [[k, str(v)] for k, v in cats.most_common(6)]})

    force_qs = ForceReport.objects.filter(org_unit__path__startswith=path)
    week = force_qs.filter(occurred_at__range=(start, end))
    kinds = Counter(week.values_list("kind", flat=True))
    reviewed = Counter(force_qs.filter(reviewed_at__range=(start, end)).values_list("outcome", flat=True))
    force = [{"heading": "Use of force this week", "rows": [
        ["Reports about incidents this week", str(week.count())],
        ["With an injury", str(week.filter(injury_member=True).count() + week.exclude(injury_member=True).filter(injury_other=True).count())],
        ["With a death", str(week.filter(fatality=True).count())],
        ["Reviewed this week: within policy", str(reviewed.get("within_policy", 0))],
        ["Reviewed this week: referred for inquiry", str(reviewed.get("referred", 0))],
        ["Awaiting review (all dates)", str(force_qs.filter(reviewed_at__isnull=True).count())]]},
        {"heading": "Use of force by kind", "columns": ["Kind", "Reports"], "rows": cl.count_rows(kinds, cl.KIND_LABELS)}]

    comp = PublicComplaint.objects.filter(org_unit__path__startswith=path)
    closed = Counter(comp.filter(closed_on__range=(d0, d1)).values_list("outcome", flat=True))
    complaints = [{"heading": "Public complaints", "note": "Counts and outcomes only. No names are stored.", "rows": [
        ["Received this week", str(comp.filter(received_on__range=(d0, d1)).count())],
        ["Closed this week", str(sum(closed.values()))],
        ["Open at the end of the week", str(comp.filter(received_on__lte=d1).exclude(closed_on__lte=d1).count())]]},
        {"heading": "Complaints closed this week, by outcome", "columns": ["Outcome", "Closed"], "rows": cl.count_rows(closed, cl.OUTCOME_LABELS)}]

    return [readiness, *callouts, *force, *complaints]


def render_pdf(user, unit, week_ending):
    d0, d1 = cl.week_bounds(week_ending)
    org = getattr(settings, "ORG_NAME", "Birmad Force")
    prepared = timezone.localtime().strftime("%Y-%m-%d %H:%M")
    return build_pdf(
        f"Weekly command report: {unit.name_en}", build(user, unit, week_ending), org=org,
        subtitle=f"Week {d0.isoformat()} to {d1.isoformat()}. Includes this unit and every unit below it. Prepared {prepared}. "
                 "Counts only: no names, service numbers or serial numbers are included.",
        footer=f"{org} - for official use")


def filename(unit, week_ending):
    safe = "".join(c if c.isalnum() else "-" for c in (unit.code or "unit")).strip("-").lower() or "unit"
    return f"command-report-{safe}-{week_ending.isoformat()}.pdf"
