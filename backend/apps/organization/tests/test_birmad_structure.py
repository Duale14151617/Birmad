"""Birmad Force: structure, ranks and seeding under the "birmad" profile. Birmad only: the Army profile is untouched."""
from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings

from apps.accounts.models import Role
from apps.organization import birmad_structure as BS
from apps.organization.models import OrganizationalUnit as OU, PlacementError, ServiceBranch, check_placement
from apps.personnel.models import AppointmentType
from apps.ranks.catalogue import BIRMAD_RANKS
from apps.ranks.models import Rank


class PlanTests(SimpleTestCase):
    def test_a_company_has_two_platoons_three_squads_each_and_two_units_per_squad(self):
        rows = BS.plan(1)
        count = lambda t: sum(1 for r in rows if r[4] == t)
        self.assertEqual((count("URUR"), count("HORIN"), count("KOOX"), count("UNUG")), (1, 2, 6, 12))
        self.assertEqual([count(t) for t in ("URUR_STAFF", "URUR_LOG", "URUR_MED", "URUR_FIN")], [1, 1, 1, 1])
        self.assertEqual([count(t) for t in ("HORIN_ADM", "HORIN_LOG", "HORIN_FIN")], [2, 2, 2])

    def test_codes_are_unique_and_every_parent_comes_before_its_children(self):
        rows = BS.plan(4)
        seen = {BS.HQ_CODE}
        for code, _, _, parent, _ in rows:
            self.assertIn(parent, seen)
            self.assertNotIn(code, seen)
            seen.add(code)

    def test_company_names_follow_the_supplied_wording(self):
        names = {r[0]: r[1] for r in BS.plan(2)}
        self.assertEqual(names["BIRMAD-U2"], "Ururka 2aad")
        self.assertTrue(names["BIRMAD-U1-STAFF"].startswith("Xafiiska Guud ee Ciidanka"))
        self.assertTrue(names["BIRMAD-U1-H1-K2-N2"].startswith("Unugta Labaad"))


@override_settings(ORG_PROFILE="birmad")
class BirmadSeedAndStructureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_reference_data", verbosity=0)

    def run_cmd(self, *args):
        out = StringIO()
        call_command("apply_birmad_structure", *args, stdout=out)
        return out.getvalue()

    def test_seed_creates_the_birmad_branch_and_no_army_branch_or_regions(self):
        self.assertTrue(ServiceBranch.objects.filter(code="BIRMAD").exists())
        self.assertFalse(ServiceBranch.objects.filter(code="ARMY").exists())
        self.assertFalse(OU.objects.filter(level="region").exists())
        self.assertEqual(OU.objects.get(level="headquarters").name_en, "Birmad Command")

    def test_seed_creates_the_first_sixteen_army_ranks_for_birmad(self):
        ranks = list(Rank.objects.filter(branch__code="BIRMAD").order_by("sort_order"))
        self.assertEqual([r.name_en for r in ranks], BIRMAD_RANKS)
        self.assertEqual(len(ranks), 16)
        self.assertTrue(all(r.code.startswith("BF-") and r.approval_status == "approved" for r in ranks))
        self.assertFalse(Rank.objects.filter(name_en__startswith="President").exists())

    def test_army_only_roles_and_the_regional_appointment_are_not_seeded(self):
        for code in ("regional_chief", "regional_commander", "ministry_viewer", "survivor_officer"):
            self.assertFalse(Role.objects.filter(code=code).exists(), code)
        self.assertTrue(Role.objects.filter(code="unit_commander").exists())
        self.assertFalse(AppointmentType.objects.filter(code="TALIYE_QAYBEED").exists())
        self.assertTrue(AppointmentType.objects.filter(code="TALIYE_URUR").exists())

    def test_vetting_and_firearms_qualifications_are_required_and_expire(self):
        from apps.training.models import Qualification
        q = {x.code: x for x in Qualification.objects.all()}
        self.assertEqual((q["VETTING"].valid_months, q["VETTING"].required), (24, True))
        self.assertEqual((q["FIREARMS"].valid_months, q["FIREARMS"].required), (12, True))

    def test_seeding_twice_changes_nothing(self):
        before = (Rank.objects.count(), Role.objects.count(), OU.objects.count())
        call_command("seed_reference_data", verbosity=0)
        self.assertEqual((Rank.objects.count(), Role.objects.count(), OU.objects.count()), before)

    def test_dry_run_writes_nothing(self):
        before = OU.objects.count()
        self.assertIn("create_unit: BIRMAD-HQ", self.run_cmd())
        self.assertEqual(OU.objects.count(), before)

    def test_apply_builds_the_battalion_and_two_companies(self):
        self.run_cmd("--apply")
        hq = OU.objects.get(code="BIRMAD-HQ")
        self.assertEqual((hq.level, hq.branch.code, hq.parent.level, hq.unit_type.code), ("branch_command", "BIRMAD", "headquarters", "GUUTO"))
        self.assertEqual(OU.objects.filter(unit_type__code="URUR").count(), 2)
        self.assertEqual(OU.objects.filter(unit_type__code="HORIN").count(), 4)
        self.assertEqual(OU.objects.filter(unit_type__code="KOOX").count(), 12)
        self.assertEqual(OU.objects.filter(unit_type__code="UNUG").count(), 24)
        unit = OU.objects.get(code="BIRMAD-U1-H2-K3-N1")
        self.assertEqual(unit.branch.code, "BIRMAD")
        self.assertEqual(unit.parent.code, "BIRMAD-U1-H2-K3")

    def test_apply_is_idempotent_and_more_companies_only_adds(self):
        self.run_cmd("--apply")
        before = set(OU.objects.values_list("code", flat=True))
        self.assertIn("already matches", self.run_cmd("--apply"))
        self.run_cmd("--apply", "--companies", "3")
        added = set(OU.objects.values_list("code", flat=True)) - before
        self.assertTrue(added and all(c.startswith("BIRMAD-U3") for c in added))

    def test_the_battalion_command_may_sit_under_the_system_headquarters_but_other_branches_may_not(self):
        hq = OU.objects.get(level="headquarters")
        birmad = ServiceBranch.objects.get(code="BIRMAD")
        self.assertEqual(check_placement("branch_command", hq, birmad), birmad)
        other = ServiceBranch.objects.create(code="OTHER", name_en="Other")
        with self.assertRaises(PlacementError):
            check_placement("branch_command", hq, other)
