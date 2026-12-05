from datetime import timedelta

from django.utils import timezone

from apps.core.testing import BaseApiTest

URL = "/api/v1/callouts/"


class CallOutApiTests(BaseApiTest):
    def body(self, **kw):
        b = {"org_unit": str(self.unit("BARI-ARMY").pk), "reference": "911-0042", "category": "robbery", "location": "Garowe",
             "received_at": (timezone.now() - timedelta(minutes=30)).isoformat()}
        b.update(kw)
        return b

    def test_log_then_record_each_step(self):
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        r = c.post(URL, self.body(), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        cid, now = r.data["id"], timezone.now()
        r = c.post(f"{URL}{cid}/times/", {"responded_at": (now - timedelta(minutes=25)).isoformat(), "version": 1}, format="json")
        self.assertEqual((r.status_code, r.data["minutes_to_respond"]), (200, 5), r.data)
        r = c.post(f"{URL}{cid}/times/", {"arrived_at": (now - timedelta(minutes=15)).isoformat(), "version": 2}, format="json")
        self.assertEqual(r.data["minutes_to_arrive"], 15)
        r = c.post(f"{URL}{cid}/times/", {"closed_at": now.isoformat(), "outcome": "arrest made", "version": 3}, format="json")
        self.assertEqual((r.status_code, r.data["outcome"]), (200, "arrest made"))
        r = c.get(URL + "?open=1")
        self.assertEqual(r.data["results"], [])

    def test_steps_cannot_skip_or_be_rewritten(self):
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        cid = c.post(URL, self.body(), format="json").data["id"]
        now = timezone.now().isoformat()
        self.assertEqual(c.post(f"{URL}{cid}/times/", {"arrived_at": now, "version": 1}, format="json").status_code, 400)
        self.assertEqual(c.post(f"{URL}{cid}/times/", {"responded_at": now, "version": 1}, format="json").status_code, 200)
        self.assertEqual(c.post(f"{URL}{cid}/times/", {"responded_at": now, "version": 2}, format="json").status_code, 400)

    def test_a_call_cannot_be_received_in_the_future(self):
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        late = (timezone.now() + timedelta(hours=2)).isoformat()
        self.assertEqual(c.post(URL, self.body(received_at=late), format="json").status_code, 400)

    def test_someone_without_the_right_cannot_log_one(self):
        c = self.client_for(self.make_user("viewer", "branch_admin", unit="BARI"))
        self.assertIn(c.post(URL, self.body(), format="json").status_code, (403,))
