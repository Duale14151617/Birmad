from datetime import timedelta

from django.utils import timezone

from apps.callouts.models import CallOut, PublicComplaint
from apps.core.testing import BaseApiTest

URL = "/api/v1/command-report/"


class CommandReportApiTests(BaseApiTest):
    def test_report_counts_and_pdf(self):
        u = self.unit("BARI-ARMY")
        now = timezone.now()
        CallOut.objects.create(org_unit=u, received_at=now - timedelta(hours=3), responded_at=now - timedelta(hours=3) + timedelta(minutes=4), category="robbery")
        PublicComplaint.objects.create(org_unit=u, received_on=timezone.localdate(), channel="phone", category="conduct")
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        r = c.get(URL, {"org_unit": str(u.pk)})
        self.assertEqual(r.status_code, 200, r.data)
        text = str(r.data["sections"])
        self.assertIn("Call-outs received", text)
        self.assertIn("4 min", text)
        p = c.get(URL + "pdf/", {"org_unit": str(u.pk)})
        self.assertEqual(p.status_code, 200)
        self.assertEqual(p["Content-Type"], "application/pdf")
        self.assertTrue(p.content.startswith(b"%PDF"))

    def test_future_week_is_refused(self):
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        bad = str(timezone.localdate() + timedelta(days=3))
        self.assertEqual(c.get(URL, {"org_unit": str(self.unit("BARI-ARMY").pk), "week_ending": bad}).status_code, 400)

    def test_someone_without_the_right_is_refused(self):
        c = self.client_for(self.make_user("plain", "member"))
        self.assertEqual(c.get(URL, {"org_unit": str(self.unit("BARI-ARMY").pk)}).status_code, 403)
