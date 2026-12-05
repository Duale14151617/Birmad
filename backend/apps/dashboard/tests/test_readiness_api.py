from datetime import date, datetime

from django.utils import timezone

from apps.core.testing import BaseApiTest
from apps.dashboard import readiness_views as rv
from apps.leave.models import RosterShift
from apps.personnel.models import Personnel
from apps.ranks.models import Rank


class ReadinessApiTests(BaseApiTest):
    def person(self, name, unit, number):
        return Personnel.objects.create(full_name=name, service_number=number, org_unit=self.unit(unit), branch=self.unit(unit).branch,
                                         rank=Rank.objects.get(code="PA-03"), status="active")

    def test_counts_on_duty_and_armed_per_child_unit(self):
        user = self.make_user("cmd", "hq_admin")
        a, b = self.person("A", "BARI-ARMY", "R1"), self.person("B", "BARI-ARMY", "R2")
        now = timezone.make_aware(datetime(2026, 12, 5, 9, 0))
        for p in (a, b):
            RosterShift.objects.create(personnel=p, org_unit=p.org_unit, duty_date=date(2026, 12, 5), shift="day")
        data = rv.build(user, self.unit("BARI"), now=now)
        self.assertEqual((data["shift"], data["totals"]["serving"], data["totals"]["on_duty"]), ("day", 2, 2))
        self.assertEqual(data["totals"]["armed_on_duty"], 0)

    def test_night_shift_after_midnight_uses_the_previous_date(self):
        user = self.make_user("cmd", "hq_admin")
        a = self.person("A", "BARI-ARMY", "R1")
        RosterShift.objects.create(personnel=a, org_unit=a.org_unit, duty_date=date(2026, 12, 4), shift="night")
        data = rv.build(user, self.unit("BARI"), now=timezone.make_aware(datetime(2026, 12, 5, 2, 0)))
        self.assertEqual((data["shift"], data["duty_date"], data["totals"]["on_duty"]), ("night", "2026-12-04", 1))

    def test_the_endpoint_answers_for_a_user_with_the_right(self):
        r = self.client_for(self.make_user("hqa", "hq_admin")).get("/api/v1/readiness/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn("totals", r.data)
