from django.test import TestCase, override_settings


class ProfileEndpointTests(TestCase):
    @override_settings(ORG_PROFILE="birmad")
    def test_the_endpoint_is_public_and_reports_the_deployment_name(self):
        r = self.client.get("/api/v1/profile/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["profile"], "birmad")
        self.assertEqual(
            (r.json()["name_en"], r.json()["name_so"], r.json()["short_name"]),
            ("Birmad Force", "Ciidanka Birmadka Booliiska", "BIRMAD"),
        )

    @override_settings(ORG_PROFILE="something-else")
    def test_an_unknown_profile_falls_back_to_the_birmad_names(self):
        self.assertEqual(self.client.get("/api/v1/profile/").json()["name_en"], "Birmad Force")
