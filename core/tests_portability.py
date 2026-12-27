from django.test import Client, TestCase


class PortableInterfaceTests(TestCase):
    def test_expired_login_gets_safe_recovery(self):
        for lang in ("ar", "en", "fr"):
            with self.subTest(lang=lang):
                path = f"/{lang}/login/"
                response = Client(enforce_csrf_checks=True).post(path, {"username": "never-echo-this"})
                self.assertContains(response, 'href="' + path + '"', status_code=403)
                self.assertContains(response, 'id="retry-heading"', status_code=403)
                self.assertNotIn(b"never-echo-this", response.content)
                self.assertIn("no-store", response.headers["Cache-Control"])

    def test_public_and_sign_in_pages(self):
        for lang in ("ar", "en", "fr"):
            with self.subTest(lang=lang):
                response = self.client.get(f"/{lang}/")
                self.assertContains(response, 'name="description"')
                self.assertNotContains(response, "Nehedrou · Nehedrou")
                self.assertContains(response, "nehedrou-child-profile-header.png")
                self.assertContains(response, 'dir="rtl"' if lang == "ar" else 'dir="ltr"')
                self.assertContains(self.client.get(f"/{lang}/login/"), "noindex")
