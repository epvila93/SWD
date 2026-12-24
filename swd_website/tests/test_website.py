import base64
import json
import re

from odoo import http
from odoo.tests import HttpCase, tagged

SPANISH_BROWSER = {"Accept-Language": "es-US,es;q=0.9"}
FORM = {"name": "Maria Lopez", "email": "maria@visitor.test", "phone": "561-555-0199", "city": "Jupiter",
        "service": "windows", "message": "Six windows, two floors."}


@tagged("post_install", "-at_install", "swd")
class TestSwdWebsite(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], order="id", limit=1)
        cls.website.company_id.write({"phone": "(561) 555-0142", "email": "office@swd.test", "x_swd_estimate_email": "quotes@swd.test"})
        cls.requests = cls.env["swd.web.request"]

    def _post(self, **changes):
        self.authenticate(None, None)
        data = {**FORM, **changes, "csrf_token": http.Request.csrf_token(self)}
        return self.url_open("/contact/request", data=data)

    def test_every_page_opens_and_shows_company_data(self):
        for path in ("/", "/about-us", "/services", "/gallery-projects", "/contact"):
            response = self.url_open(path)
            self.assertEqual(response.status_code, 200, path)
            self.assertIn("(561) 555-0142", response.text, path)
            self.assertNotIn("555-5556", response.text, "El teléfono de muestra de Odoo no debe salir")
            self.assertNotIn("John Smith", response.text, "Nada de testimonios inventados")

    def test_old_addresses_still_work(self):
        self.assertTrue(self.url_open("/about-us/").url.endswith("/about-us"))
        self.assertTrue(self.url_open("/contactus").url.endswith("/contact"))

    def test_english_unless_the_visitor_chooses_spanish(self):
        for path in ("/", "/web/login", "/contact"):
            response = self.url_open(path, headers=SPANISH_BROWSER)
            self.assertIn('lang="en-US"', response.text, path)
            self.assertNotIn("/es", response.url.split("://")[1].split("/", 1)[1][:3], path)
        spanish = self.url_open("/es/services")
        self.assertIn("Puertas resistentes a huracanes", spanish.text)
        self.assertIn("Servicios", spanish.text)

    def test_search_data_is_valid_and_true(self):
        page = self.url_open("/").text
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)[1])
        self.assertEqual(data["telephone"], "(561) 555-0142")
        self.assertNotIn("aggregateRating", data)

    def test_request_reaches_the_office(self):
        response = self._post()
        self.assertIn("We received your request", response.text)
        record = self.requests.search([("x_email", "=", "maria@visitor.test")])
        self.assertEqual((record.x_name, record.x_service, record.x_state), ("Maria Lopez", "windows", "new"))
        mail = self.env["mail.mail"].search([("subject", "ilike", "Maria Lopez")])
        self.assertEqual((mail.email_to, mail.reply_to), ("quotes@swd.test", "maria@visitor.test"))
        manager = self.env["res.users"].create({
            "name": "Boss", "login": "boss@swd.test", "group_ids": [(4, self.env.ref("swd_base.group_swd_manager").id)]})
        alerts = self.env["project.project"].with_user(manager)._swd_dashboard_attention()
        self.assertEqual(alerts[0]["kind"], "web_requests")

    def test_bad_requests_are_explained_and_not_saved(self):
        before = self.requests.search_count([])
        self.assertIn("Check the email address", self._post(email="not-an-email").text)
        self.assertIn("Write your name", self._post(name="  ").text)
        self._post(company_site="http://spam.test")
        self.assertEqual(self.requests.search_count([]), before)

    def test_what_visitors_write_is_never_run(self):
        self._post(name="<script>alert(1)</script>", message="<img src=x onerror=alert(1)>")
        mail = self.env["mail.mail"].search([("reply_to", "=", "maria@visitor.test")])
        self.assertNotIn("<script", mail.body_html)
        self.assertNotIn("<img src=x", mail.body_html)
        self.assertIn("&lt;img src=x", mail.body_html)

    def test_hourly_limit(self):
        self.requests.create([{"x_name": str(i), "x_email": "a@b.test"} for i in range(60)])
        self.assertIn("Please call us", self._post().text)
        self.assertFalse(self.requests.search([("x_email", "=", "maria@visitor.test")]))

    def test_start_estimate_reuses_the_client(self):
        client = self.env["res.partner"].create({"name": "Maria", "email": "Maria@visitor.test"})
        record = self.requests.create({"x_name": "Maria Lopez", "x_email": "maria@visitor.test"})
        action = record.action_start_estimate()
        self.assertEqual(action["context"]["default_partner_id"], client.id)
        self.assertEqual((record.x_state, record.x_partner_id), ("converted", client))
        other = self.requests.create({"x_name": "New One", "x_email": "new@visitor.test"})
        other.action_start_estimate()
        self.assertEqual((other.x_partner_id.x_swd_role, other.x_partner_id.lang), ("client", "en_US"))

    def test_only_published_photos_open(self):
        photo = self.env["ir.attachment"].create({"name": "a.png", "raw": self._png(), "mimetype": "image/png"})
        work = self.env["swd.gallery.work"].create({
            "x_name": "Villa", "x_photo_ids": [(6, 0, photo.ids)], "x_client_ok": True, "x_company_id": self.website.company_id.id})
        url = f"/gallery-projects/photo/{work.id}/{photo.id}"
        self.assertEqual(self.url_open(url).status_code, 404)
        work.action_publish()
        self.assertEqual(self.url_open(url).status_code, 200)
        self.assertEqual(self.url_open(f"/gallery-projects/photo/{work.id}/{photo.id + 1}").status_code, 404)
        self.assertIn("Villa", self.url_open("/gallery-projects").text)

    @staticmethod
    def _png():
        return base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")

    def test_new_contacts_are_english(self):
        self.assertEqual(self.env["res.partner"].with_context(lang="es_US").create({"name": "Nuevo"}).lang, "en_US")
        self.assertEqual(self.env["swd.client.wizard"].with_context(lang="es_US").new({}).x_lang, "en_US")

    def test_portal_follows_the_language_of_each_client(self):
        portal = self.env.ref("base.group_portal").ids
        for lang, expected in (("es_US", "/es/my"), ("en_US", "/my")):
            login = f"client.{lang}@swd.test"
            self.env["res.users"].create({"name": login, "login": login, "password": login, "lang": lang, "group_ids": [(6, 0, portal)]})
            self.authenticate(None, None)
            self.opener.cookies.set("frontend_lang", "en_US")
            data = {"login": login, "password": login, "redirect": "/my", "csrf_token": http.Request.csrf_token(self)}
            path = self.url_open("/web/login", data=data).url.split("://")[1].split("/", 1)[1]
            self.assertTrue(f"/{path}".startswith(expected), path)
            self.opener.cookies.clear()

    def test_language_that_is_not_installed_never_breaks_a_page(self):
        """Un navegador o una cookie de otro sitio pueden pedir es_419; aquí solo hay inglés y español de EE. UU."""
        self.opener.headers["Accept-Language"] = "es-419,es;q=0.9"
        for cookie in (None, "es_419"):
            if cookie:
                self.opener.cookies.set("frontend_lang", cookie)
            for path in ("/", "/contact", "/gallery-projects", "/web/login"):
                self.assertEqual(self.url_open(path).status_code, 200, path)
