"""Training data for a Birmad training copy: it fills the battalion with invented people, roster, weapons, qualifications and activity, and removes cleanly."""
from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.callouts.models import CallOut, ForceReport, PublicComplaint
from apps.dashboard import readiness_views
from apps.leave.models import RosterShift
from apps.organization.models import OrganizationalUnit as OU
from apps.personnel.models import Personnel
from apps.training.models import PersonQualification
from apps.weapons.models import WeaponCustody


@override_settings(ORG_PROFILE="birmad")
class TrainingDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_reference_data", verbosity=0)
        call_command("apply_birmad_structure", "--apply", "--companies", "2", verbosity=0)

    def test_adds_a_realistic_battalion_and_is_safe_to_repeat(self):
        call_command("seed_birmad_training", "--people", "60", verbosity=0)
        self.assertEqual(Personnel.objects.filter(service_number__startswith="TRN-").count(), 60)
        self.assertTrue(RosterShift.objects.exists())
        self.assertTrue(WeaponCustody.objects.filter(returned_at__isnull=True).exists())
        self.assertTrue(PersonQualification.objects.exists())
        self.assertTrue(CallOut.objects.filter(created_by_username="training").exists())
        self.assertEqual(ForceReport.objects.count(), 3)
        self.assertEqual(PublicComplaint.objects.count(), 8)
        call_command("seed_birmad_training", "--people", "60", verbosity=0)
        self.assertEqual(Personnel.objects.filter(service_number__startswith="TRN-").count(), 60)
        self.assertEqual(CallOut.objects.count(), 14)

    def test_the_readiness_board_has_something_to_show(self):
        call_command("seed_birmad_training", "--people", "60", verbosity=0)
        from apps.accounts.models import User
        user = User.objects.create_user("t", password="x" * 14, full_name="T")
        data = readiness_views.build(user, OU.objects.get(code="BIRMAD-HQ"))
        self.assertGreater(data["totals"]["on_duty"], 0)
        self.assertGreater(data["totals"]["armed_on_duty"] + data["totals"]["armed_not_on_duty"], 0)

    def test_delete_removes_only_training_data(self):
        call_command("seed_birmad_training", "--people", "30", verbosity=0)
        call_command("seed_birmad_training", "--delete", verbosity=0)
        self.assertEqual(Personnel.objects.filter(service_number__startswith="TRN-").count(), 0)
        self.assertEqual((CallOut.objects.count(), ForceReport.objects.count(), PublicComplaint.objects.count()), (0, 0, 0))
        self.assertEqual(WeaponCustody.objects.count(), 0)
