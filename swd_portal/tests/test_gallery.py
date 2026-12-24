import base64
import re

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, new_test_user, tagged

PIXEL = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
PNG = base64.b64encode(PIXEL)
FINE_PRINT = "anyone you share the link with can see it"


@tagged("post_install", "-at_install", "swd")
class TestGalleryAndPrivacy(HttpCase):
    """El estimado enseña trabajos publicados; con el contrato firmado su enlace deja de abrir."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        user = new_test_user(cls.env, login="gallery_owner", password="gallery_owner1", groups="base.group_portal")
        cls.client = user.partner_id
        cls.client.write({"name": "Gallery Owner", "email": "owner@client.test"})
        cls.project = cls.env["project.project"].create(
            {"name": "Done job", "x_is_swd": True, "partner_id": cls.client.id, "x_physical_status": "in_progress"})
        cls.access = cls.env["swd.portal.access"].create({"x_project_id": cls.project.id, "x_partner_id": cls.client.id})
        cls.photo, cls.secret = (cls.env["ir.attachment"].create({"name": name, "datas": PNG}) for name in ("a.png", "b.png"))
        # La demo trae su propia galería: aquí solo cuenta la de la prueba.
        cls.env["swd.gallery.work"].search([]).action_unpublish()
        cls.work = cls.env["swd.gallery.work"].create({
            "x_name": "Ocean sliders", "x_city": "Jupiter", "x_client_ok": True, "x_project_id": cls.project.id,
            "x_photo_ids": [Command.link(cls.photo.id)]})
        cls.work.action_publish()
        cls.order = cls.env["sale.order"].create({
            "x_is_estimate": True, "partner_id": cls.client.id, "x_title": "Patio door",
            "order_line": [Command.create({
                "product_id": cls.env.ref("swd_contract.product_swd_work").id, "name": "Secret slider",
                "price_unit": 1000.0, "tax_ids": [Command.clear()]})]})
        cls.order.action_swd_mark_sent()
        cls.link = cls.order.get_portal_url()

    def _get(self, path=""):
        return self.url_open(f"/my/estimate/{self.order.id}{path}?access_token={self.token}")

    def setUp(self):
        super().setUp()
        self.token = self.order.access_token

    def test_only_published_photos_open(self):
        self.assertIn("Ocean sliders", self._get().text)
        self.assertIn("Ocean sliders", self._get("/gallery").text)
        photo = self._get(f"/photo/{self.work.id}/{self.photo.id}")
        self.assertEqual((photo.status_code, photo.headers["Content-Type"]), (200, "image/png"))
        self.assertEqual(self._get(f"/photo/{self.work.id}/{self.secret.id}").status_code, 404)
        self.assertEqual(self.url_open(f"/my/estimate/{self.order.id}/photo/{self.work.id}/{self.photo.id}").status_code, 404)
        self.work.action_unpublish()
        self.assertNotIn("Ocean sliders", self._get().text)
        self.assertNotIn("Our completed projects", self._get("/gallery").text)
        self.assertEqual(self._get(f"/photo/{self.work.id}/{self.photo.id}").status_code, 404)

    def test_the_office_can_leave_the_gallery_out(self):
        self.assertTrue(self.order.x_gallery_url)
        self.order.x_show_gallery = False
        self.assertFalse(self.order.x_gallery_url)
        self.assertNotIn("Ocean sliders", self._get().text)

    def test_publishing_needs_photos_and_consent(self):
        draft = self.env["swd.gallery.work"].create({"x_name": "No photos", "x_client_ok": True})
        with self.assertRaises(UserError):
            draft.action_publish()
        draft.write({"x_photo_ids": [Command.link(self.photo.id)], "x_client_ok": False})
        with self.assertRaises(UserError):
            draft.action_publish()

    def test_fine_print_is_everywhere(self):
        """No es un campo: nadie puede borrarlo desde la oficina."""
        self.assertIn(FINE_PRINT, self._get().text)
        html = self.env["ir.actions.report"]._render_qweb_html("swd_contract.report_swd_estimate", self.order.ids)[0]
        self.assertIn(FINE_PRINT, html.decode())

    def test_email_leaves_from_the_company(self):
        self.env.company.x_swd_estimate_email = "estimates@swd.test"
        template = self.env.ref("swd_contract.mail_template_estimate")
        values = template._generate_template(self.order.ids, ("email_from", "reply_to", "body_html"))[self.order.id]
        self.assertIn("estimates@swd.test", values["email_from"])
        self.assertIn("estimates@swd.test", values["reply_to"])
        self.assertIn("without a password", values["body_html"])
        self.assertIn(f"/my/estimate/{self.order.id}/gallery", values["body_html"])

    def _signed_contract(self):
        self.order.action_confirm()
        contract = self.env["swd.contract"].create({
            "x_project_id": self.project.id, "x_title": "Patio door", "x_signer_id": self.client.id,
            "x_line_ids": [Command.create({"x_name": "Door", "x_price_unit": 1000.0})],
            "x_milestone_ids": [Command.create({"x_name": "Single payment", "x_percent": 100.0})]})
        self.order.x_contract_id = contract
        contract.with_context(swd_skip_pdf=True).action_send()
        self.assertIn("Secret slider", self._get().text)
        contract.with_context(swd_skip_pdf=True)._swd_sign({"name": "Gallery Owner"})
        return contract

    def test_signing_makes_everything_private(self):
        self._signed_contract()
        self.assertEqual(self.order.x_closed_token, self.token)
        page = self._get()
        self.assertEqual(page.status_code, 200)
        self.assertIn("now private", page.text)
        self.assertNotIn("Secret slider", page.text)
        self.assertNotIn("1,000.00", page.text)
        self.assertIn("now private", self._get("/gallery").text)
        for path in ("/pdf", f"/photo/{self.work.id}/{self.photo.id}"):
            self.assertEqual(self._get(path).status_code, 404, path)
        generic = self.url_open(f"/my/orders/{self.order.id}?access_token={self.token}")
        self.assertNotIn("Secret slider", generic.text)
        # Un enlace generado otra vez tampoco abre el documento.
        self.token = self.order._portal_ensure_token()
        self.assertNotIn("Secret slider", self._get().text)
        self.assertEqual(self._get("/pdf").status_code, 404)

    def _review(self, **data):
        self.authenticate("gallery_owner", "gallery_owner1")
        page = self.url_open(f"/my/swd/{self.project.id}/contact").text
        token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        response = self.url_open(f"/my/swd/{self.project.id}/review", data={"csrf_token": token, **data})
        self.env.invalidate_all()
        return response

    def test_review_is_shown_only_with_permission(self):
        self.assertEqual(self._review(rating="5", body="Great crew").status_code, 403)
        self.project.x_physical_status = "completed"
        self._review(rating="9", body="Great crew")
        self.assertFalse(self.project.x_review_rating)
        self._review(rating="5", body="Great crew")
        self.assertEqual((self.project.x_review_rating, self.project.x_review_partner_id), ("5", self.client))
        self.assertNotIn("Great crew", self._get("/gallery").text)
        self._review(rating="5", body="Great crew", public="1")
        self.assertIn("Great crew", self._get("/gallery").text)

    def test_the_office_never_writes_reviews(self):
        sales = new_test_user(self.env, login="gallery_sales", groups="swd_base.group_swd_sales")
        with self.assertRaises(UserError):
            self.project.with_user(sales).write({"x_review_rating": "5"})
        action = self.project.with_user(sales).action_swd_gallery()
        self.assertEqual(action["res_id"], self.work.id)

    def test_site_staff_cannot_publish(self):
        site = new_test_user(self.env, login="gallery_site", groups="swd_base.group_swd_site_manager")
        with self.assertRaises(AccessError):
            self.work.with_user(site).action_unpublish()

    def test_my_account_goes_to_the_projects(self):
        self.authenticate("gallery_owner", "gallery_owner1")
        page = self.url_open("/my")
        self.assertIn(f"/my/swd/{self.project.id}", page.url)
        self.assertIn("swd-hero", page.text)
        new_test_user(self.env, login="no_project", password="no_project1", groups="base.group_portal")
        self.authenticate("no_project", "no_project1")
        self.assertNotIn("/my/swd", self.url_open("/my").url)
