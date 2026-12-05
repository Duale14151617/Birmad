"""Training intakes: the pure rules, then registration, closing and posting through the API."""
from datetime import date

from django.test import SimpleTestCase

from apps.core.testing import BaseApiTest
from apps.organization.models import OrganizationalUnit as OU
from apps.personnel.models import Personnel
from apps.training import intakes as rules
from apps.training.intake_views import awaiting_posting_count
from apps.training.models import Intake, IntakeMember, TrainingSchool

T = "/api/v1/training/"


class RuleTests(SimpleTestCase):
    def test_state_of_a_completed_person_depends_on_where_they_are(self):
        self.assertEqual(rules.member_state("completed", "a", "a"), "awaiting_posting")
        self.assertEqual(rules.member_state("completed", "b", "a"), "posted")
        self.assertEqual(rules.member_state("in_training", "b", "a"), "in_training")
        self.assertEqual(rules.member_state("failed", "a", "a"), "failed")

    def test_rows_are_cleaned_and_checked(self):
        rows, errors = rules.clean_rows([{"full_name": "  Ali   Warsame ", "service_number": "B-1", "phone": "+252 61 1234567"},
                                         {"full_name": "", "service_number": "b-1"},
                                         {"full_name": "X", "phone": "abc"}])
        self.assertEqual(rows[0]["full_name"], "Ali Warsame")
        self.assertEqual(sorted(errors), [(2, "full_name", "name_required"), (2, "service_number", "number_repeated"), (3, "phone", "phone_invalid")])

    def test_an_empty_or_oversized_list_is_refused(self):
        self.assertEqual(rules.clean_rows([])[1], [(0, "members", "members_required")])
        self.assertEqual(rules.clean_rows([{"full_name": "A"}] * 501)[1], [(0, "members", "too_many_members")])

    def test_counts_and_status_word(self):
        c = rules.counts(["in_training", "awaiting_posting", "posted"])
        self.assertEqual((c["enrolled"], c["in_training"], c["awaiting_posting"], c["posted"]), (3, 1, 1, 1))
        self.assertEqual(rules.intake_status(c), "in_training")
        self.assertEqual(rules.intake_status(rules.counts(["awaiting_posting", "posted"])), "awaiting_postings")
        self.assertEqual(rules.intake_status(rules.counts(["posted", "failed"])), "posted")


class IntakeApiTests(BaseApiTest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        for code, parent in (("BARI-ARMY-HOLD", "BARI-ARMY"), ("BARI-ARMY-POST", "BARI-ARMY")):
            OU.objects.create(code=code, name_en=code, level="unit", parent=OU.objects.get(code=parent))
        cls.school = TrainingSchool.objects.create(code="t1", name_en="Test school")

    def admin(self):
        return self.client_for(self.make_user("hqadmin", "hq_admin"))

    def body(self, **kw):
        b = {"number": 12, "school": str(self.school.pk), "holding_unit": str(self.unit("BARI-ARMY-HOLD").pk), "start_date": "2026-03-01",
             "members": [{"full_name": "Ali Warsame", "service_number": "B-1", "phone": ""}, {"full_name": "Hodan Said", "service_number": "B-2"}]}
        b.update(kw)
        return b

    def register(self, c, **kw):
        return c.post(T + "intakes/", self.body(**kw), format="json")

    def test_registering_creates_the_intake_and_the_people_in_one_step(self):
        r = self.register(self.admin())
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual((r.data["number"], r.data["counts"]["in_training"], r.data["status"]), (12, 2, "in_training"))
        self.assertEqual(Personnel.objects.filter(service_number__in=["B-1", "B-2"]).count(), 2)
        p = Personnel.objects.get(service_number="B-1")
        self.assertEqual((p.org_unit.code, p.intake_membership.intake.number), ("BARI-ARMY-HOLD", 12))

    def test_a_bad_list_creates_nothing(self):
        c = self.admin()
        bad = self.body(members=[{"full_name": "Ali", "service_number": "B-1"}, {"full_name": "", "service_number": "B-3"}])
        self.assertEqual(self.register(c, **bad).status_code, 400)
        self.assertEqual((Intake.objects.count(), Personnel.objects.count()), (0, 0))

    def test_a_taken_service_number_or_intake_number_is_refused(self):
        c = self.admin()
        self.assertEqual(self.register(c).status_code, 201)
        self.assertEqual(self.register(c, number=13).status_code, 400)  # B-1 and B-2 already exist
        self.assertEqual(self.register(c, members=[{"full_name": "New", "service_number": "B-9"}]).status_code, 400)  # number 12 exists

    def test_training_rights_alone_cannot_register_people(self):
        trainer = self.client_for(self.make_user("trainer", "training_admin", unit="BARI"))
        self.assertEqual(self.register(trainer).status_code, 403)
        self.assertEqual(Intake.objects.count(), 0)

    def test_closing_training_then_posting_changes_the_derived_state(self):
        c = self.admin()
        d = self.register(c).data
        by_name = {m["full_name"]: m for m in d["members"]}
        r = c.post(f"{T}intakes/{d['id']}/member-status/", {"member": by_name["Hodan Said"]["id"], "status": "failed", "version": 1}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        r = c.post(f"{T}intakes/{d['id']}/complete-all/", {"completed_on": "2026-06-01"}, format="json")
        self.assertEqual((r.data["counts"]["awaiting_posting"], r.data["counts"]["failed"], r.data["status"]), (1, 1, "awaiting_postings"))
        self.assertEqual(awaiting_posting_count(self.make_user("viewer", "hq_admin")), 1)
        Personnel.objects.filter(service_number="B-1").update(org_unit=self.unit("BARI-ARMY-POST"))  # what an approved transfer does
        r = c.get(f"{T}intakes/{d['id']}/")
        self.assertEqual((r.data["counts"]["posted"], r.data["status"]), (1, "posted"))
        self.assertEqual(awaiting_posting_count(self.make_user("viewer2", "hq_admin")), 0)

    def test_a_closed_person_cannot_be_closed_again(self):
        c = self.admin()
        d = self.register(c).data
        m = d["members"][0]
        body = {"member": m["id"], "status": "withdrawn", "version": 1}
        self.assertEqual(c.post(f"{T}intakes/{d['id']}/member-status/", body, format="json").status_code, 200)
        self.assertEqual(c.post(f"{T}intakes/{d['id']}/member-status/", {**body, "version": 2}, format="json").status_code, 400)
        self.assertEqual(IntakeMember.objects.get(pk=m["id"]).status, "withdrawn")

    def test_completion_needs_a_date_not_before_the_start(self):
        c = self.admin()
        d = self.register(c).data
        self.assertEqual(c.post(f"{T}intakes/{d['id']}/complete-all/", {}, format="json").status_code, 400)
        self.assertEqual(c.post(f"{T}intakes/{d['id']}/complete-all/", {"completed_on": "2026-02-01"}, format="json").status_code, 400)
        self.assertEqual(c.post(f"{T}intakes/{d['id']}/complete-all/", {"completed_on": date(2026, 6, 1).isoformat()}, format="json").status_code, 200)
