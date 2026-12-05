"""Modules a deployment switches off (promotion, survivor benefits) lose their permissions everywhere, whatever the roles say."""
from django.test import override_settings

from apps.core.testing import BaseApiTest


class DisabledModuleTests(BaseApiTest):
    def codes(self, name):
        from apps.accounts import scope
        return scope.permission_codes(self.make_user(name, "hq_admin"))

    def test_nothing_is_removed_by_default_in_tests(self):
        codes = self.codes("a")
        self.assertTrue(any(c.startswith("promotion.") for c in codes))

    @override_settings(DISABLED_PERMISSION_PREFIXES=("promotion.", "survivor."))
    def test_switched_off_modules_lose_their_permissions(self):
        codes = self.codes("b")
        self.assertFalse([c for c in codes if c.startswith(("promotion.", "survivor."))])
        self.assertIn("personnel.view", codes)

    @override_settings(DISABLED_PERMISSION_PREFIXES=("promotion.",))
    def test_the_server_refuses_a_switched_off_endpoint(self):
        client = self.client_for(self.make_user("c", "hq_admin"))
        self.assertEqual(client.get("/api/v1/promotion/eligibility/").status_code, 403)

    @override_settings(DISABLED_PERMISSION_PREFIXES=("survivor.",))
    def test_the_other_module_keeps_working(self):
        from apps.accounts import scope
        self.assertTrue(any(c.startswith("promotion.") for c in scope.permission_codes(self.make_user("d", "hq_admin"))))
