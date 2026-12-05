from datetime import timedelta

from django.utils import timezone

from apps.callouts.models import PublicComplaint
from apps.core.testing import BaseApiTest

URL = "/api/v1/complaints/"


class ComplaintApiTests(BaseApiTest):
    def body(self, **kw):
        b = {"org_unit": str(self.unit("BARI-ARMY").pk), "received_on": str(timezone.localdate() - timedelta(days=2)), "channel": "phone", "category": "conduct"}
        b.update(kw)
        return b

    def test_log_close_and_count(self):
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        r = c.post(URL, self.body(), format="json")
        self.assertEqual((r.status_code, r.data["status"]), (201, "open"), r.data)
        r = c.post(f"{URL}{r.data['id']}/close/", {"outcome": "resolved", "version": 1}, format="json")
        self.assertEqual((r.status_code, r.data["status"], r.data["outcome"]), (200, "closed", "resolved"), r.data)
        s = c.get(URL).data["summary"]
        self.assertEqual((s["total"], s["open"], s["by_outcome"]["resolved"], s["by_category"]["conduct"]), (1, 0, 1, 1))
        self.assertEqual(c.post(f"{URL}{r.data['id']}/close/", {"outcome": "referred", "version": 2}, format="json").status_code, 400)

    def test_nothing_personal_is_accepted_or_returned(self):
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        r = c.post(URL, self.body(name="Some Person", phone="252611", statement="text"), format="json")
        self.assertEqual(r.status_code, 201)
        stored = {f.name for f in PublicComplaint._meta.get_fields()}
        self.assertFalse(stored & {"name", "phone", "statement", "note", "complainant", "personnel", "member"})
        self.assertFalse(set(r.data) & {"name", "phone", "statement"})

    def test_close_before_received_and_future_receipt_are_refused(self):
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        cid = c.post(URL, self.body(), format="json").data["id"]
        early = str(timezone.localdate() - timedelta(days=9))
        self.assertEqual(c.post(f"{URL}{cid}/close/", {"outcome": "resolved", "closed_on": early, "version": 1}, format="json").status_code, 400)
        self.assertEqual(c.post(URL, self.body(received_on=str(timezone.localdate() + timedelta(days=5))), format="json").status_code, 400)

    def test_someone_without_the_right_is_refused(self):
        c = self.client_for(self.make_user("plain", "member"))
        self.assertEqual(c.get(URL).status_code, 403)
        self.assertEqual(c.post(URL, self.body(), format="json").status_code, 403)
