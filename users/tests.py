from django.test import SimpleTestCase

from users.forms import UserProfileForm


class UserProfileFormTests(SimpleTestCase):
    def test_contact_link_auto_adds_https(self):
        form = UserProfileForm(data={"contact_link": "wa.me/2348012345678"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["contact_link"], "https://wa.me/2348012345678")

    def test_contact_link_rejects_non_http_scheme(self):
        form = UserProfileForm(data={"contact_link": "javascript:alert(1)"})
        self.assertFalse(form.is_valid())
        self.assertIn("contact_link", form.errors)

    def test_contact_link_rejects_embedded_credentials(self):
        form = UserProfileForm(data={"contact_link": "https://user:pass@example.com"})
        self.assertFalse(form.is_valid())
        self.assertIn("contact_link", form.errors)
