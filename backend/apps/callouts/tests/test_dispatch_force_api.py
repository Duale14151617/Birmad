from datetime import timedelta

from django.utils import timezone

from apps.callouts.models import CallOut, DispatchSender
from apps.core.testing import BaseApiTest
from apps.organization.models import OrganizationalUnit
from apps.personnel.models import Personnel
from apps.ranks.models import Rank
from apps.sms.services import handle_inbound

CALLS = "/api/v1/callouts/"
FORCE = "/api/v1/force-reports/"
PHONE = "252611112222"


class DispatchSmsTests(BaseApiTest):
    def setUp(self):
        super().setUp()
        OrganizationalUnit.objects.filter(code="BARI-ARMY").update(code="BIRMAD-U1")

    def test_registered_number_logs_a_call_and_a_resend_is_not_doubled(self):
        DispatchSender.objects.create(phone_key=PHONE, label="Centre")
        r = handle_inbound(PHONE, "CALL U1 911-0042 robbery Garowe market")
        self.assertEqual(r, "OK call 911-0042 logged for BIRMAD-U1.")
        c = CallOut.objects.get()
        self.assertEqual((c.category, c.location, c.created_by_username), ("robbery", "Garowe market", "sms:Centre"))
        self.assertIn("already logged", handle_inbound(PHONE, "CALL U1 911-0042 robbery"))
        self.assertEqual(CallOut.objects.count(), 1)

    def test_unknown_number_or_unit_gets_the_same_generic_answer(self):
        self.assertEqual(handle_inbound("252699999999", "CALL U1 911-1 robbery"), "Could not complete that request.")
        DispatchSender.objects.create(phone_key=PHONE)
        self.assertEqual(handle_inbound(PHONE, "CALL U9 911-1 robbery"), "Could not complete that request.")
        self.assertEqual(CallOut.objects.count(), 0)

    def test_a_switched_off_number_is_refused(self):
        DispatchSender.objects.create(phone_key=PHONE, active=False)
        self.assertEqual(handle_inbound(PHONE, "CALL U1 911-1 robbery"), "Could not complete that request.")

    def test_manager_registers_and_switches_off_a_number(self):
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        r = c.post(CALLS + "senders/add/", {"phone": "+252 61 111 2222", "label": "Centre"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["phone"], "********2222")
        self.assertEqual(c.post(CALLS + "senders/add/", {"phone": PHONE}, format="json").status_code, 400)
        r = c.post(f"{CALLS}{r.data['id']}/senders/off/", {"version": 1}, format="json")
        self.assertEqual((r.status_code, r.data["active"]), (200, False))
        self.assertEqual(handle_inbound(PHONE, "CALL U1 911-1 robbery"), "Could not complete that request.")

    def test_call_made_by_sms_is_marked_in_the_log(self):
        DispatchSender.objects.create(phone_key=PHONE, label="Centre")
        handle_inbound(PHONE, "CALL U1 911-7 fire")
        c = self.client_for(self.make_user("cmd", "hq_admin"))
        self.assertTrue(c.get(CALLS).data["results"][0]["by_sms"])


class ForceReportApiTests(BaseApiTest):
    def person(self, name, number, unit="BARI-ARMY"):
        return Personnel.objects.create(full_name=name, service_number=number, org_unit=self.unit(unit), branch=self.unit(unit).branch,
                                        rank=Rank.objects.get(code="PA-03"), status="active")

    def body(self, p, **kw):
        b = {"personnel": str(p.pk), "kind": "discharge_operational", "rounds_fired": 3, "statement": "Fired at the tyres of a fleeing car.",
             "occurred_at": (timezone.now() - timedelta(hours=2)).isoformat()}
        b.update(kw)
        return b

    def test_report_then_independent_review(self):
        p = self.person("Ali", "F1")
        reporter = self.client_for(self.make_user("rep", "hq_admin"))
        r = reporter.post(FORCE, self.body(p), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        fid = r.data["id"]
        self.assertEqual(r.data["status"], "submitted")
        # the reporter cannot review their own report
        r = reporter.post(f"{FORCE}{fid}/review/", {"outcome": "within_policy", "version": 1}, format="json")
        self.assertEqual(r.status_code, 400, r.data)
        other = self.client_for(self.make_user("rev", "hq_admin"))
        self.assertEqual(other.post(f"{FORCE}{fid}/review/", {"outcome": "referred", "version": 1}, format="json").status_code, 400)  # note needed
        r = other.post(f"{FORCE}{fid}/review/", {"outcome": "referred", "note": "Send to inquiry", "version": 1}, format="json")
        self.assertEqual((r.status_code, r.data["status"], r.data["reviewed_by"]), (200, "reviewed", "rev"), r.data)
        r = other.post(f"{FORCE}{fid}/review/", {"outcome": "within_policy", "version": 2}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_the_member_cannot_review_a_report_about_themselves(self):
        p = self.person("Ali", "F1")
        reporter = self.client_for(self.make_user("rep", "hq_admin"))
        fid = reporter.post(FORCE, self.body(p), format="json").data["id"]
        me = self.make_user("ali", "hq_admin")
        Personnel.objects.filter(pk=p.pk).update(account=me)
        r = self.client_for(me).post(f"{FORCE}{fid}/review/", {"outcome": "within_policy", "version": 1}, format="json")
        self.assertEqual(r.status_code, 400, r.data)

    def test_a_discharge_needs_rounds_and_a_weapon_must_have_been_issued(self):
        p = self.person("Ali", "F1")
        c = self.client_for(self.make_user("rep", "hq_admin"))
        self.assertEqual(c.post(FORCE, self.body(p, rounds_fired=None), format="json").status_code, 400)
        r = c.post(FORCE, self.body(p, weapon="8b1d6f8e-0000-4000-8000-000000000001"), format="json")
        self.assertEqual((r.status_code, r.data["errors"][0]["field"] if "errors" in r.data else "weapon"), (400, "weapon"))

    def test_linked_to_a_callout_and_listed_for_the_unit(self):
        p = self.person("Ali", "F1")
        c = self.client_for(self.make_user("rep", "hq_admin"))
        call = c.post(CALLS, {"org_unit": str(self.unit("BARI-ARMY").pk), "reference": "911-1", "category": "robbery",
                              "received_at": (timezone.now() - timedelta(hours=3)).isoformat()}, format="json").data
        r = c.post(FORCE, self.body(p, callout=call["id"]), format="json")
        self.assertEqual((r.status_code, r.data["callout"]["reference"]), (201, "911-1"), r.data)
        self.assertEqual(len(c.get(FORCE + "?pending=1").data["results"]), 1)

    def test_someone_without_the_right_sees_nothing_and_cannot_report(self):
        p = self.person("Ali", "F1")
        c = self.client_for(self.make_user("plain", "member"))
        self.assertEqual(c.post(FORCE, self.body(p), format="json").status_code, 403)
        self.assertEqual(c.get(FORCE).status_code, 403)

    def test_future_time_is_refused(self):
        p = self.person("Ali", "F1")
        c = self.client_for(self.make_user("rep", "hq_admin"))
        late = (timezone.now() + timedelta(hours=2)).isoformat()
        self.assertEqual(c.post(FORCE, self.body(p, occurred_at=late), format="json").status_code, 400)
