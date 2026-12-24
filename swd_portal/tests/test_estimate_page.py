import re

from markupsafe import Markup

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "swd")
class TestEstimatePage(HttpCase):
    """El cliente abre el estimado desde el correo, sin usuario: el enlace es la única llave."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        partner = cls.env["res.partner"].create({"name": "Estimate Client", "email": "estimate@client.test"})
        cls.order = cls.env["sale.order"].create({
            "x_is_estimate": True, "partner_id": partner.id, "x_title": "Patio door", "x_fee_percent": 10.0,
            "order_line": [Command.create({
                "product_id": cls.env.ref("swd_contract.product_swd_work").id, "name": "Slider", "price_unit": 1000.0,
                "tax_ids": [Command.clear()],
            })],
        })

    def _post(self, action, page, **data):
        token = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)
        url = f"/my/estimate/{self.order.id}/{action}?access_token={self.order.access_token}"
        return self.url_open(url, data={"csrf_token": token, **data})

    def _sent_page(self):
        self.order.action_swd_mark_sent()
        url = self.order.get_portal_url()
        self.assertIn(f"/my/estimate/{self.order.id}", url)
        return self.url_open(url)

    def test_client_approves_what_is_on_screen(self):
        page = self._sent_page()
        self.assertEqual(page.status_code, 200)
        self.assertIn("1,100.00", page.text)
        self._post("approve", page, name="Ana Client", total="900")
        self.assertEqual(self.order.x_estimate_state, "sent")
        self._post("approve", page, name="Ana Client", total="1100.0")
        self.assertEqual(self.order.x_estimate_state, "approved")
        self.assertEqual(self.order.signed_by, "Ana Client")

    def test_question_keeps_it_open(self):
        self._post("question", self._sent_page(), comment="Can you do bronze frames?")
        self.assertEqual(self.order.x_estimate_state, "sent")
        self.assertIn("bronze frames", " ".join(self.order.message_ids.mapped("body")))

    def test_without_the_link_there_is_nothing(self):
        self._sent_page()
        self.assertEqual(self.url_open(f"/my/estimate/{self.order.id}").status_code, 404)
        self.assertEqual(self.url_open(f"/my/estimate/{self.order.id}?access_token=wrong").status_code, 404)

    def test_draft_and_lost_explain_why(self):
        """El enlace del correo nunca acaba en "página no encontrada", y tampoco enseña el documento."""
        for state, text in (("draft", "We are updating your estimate"), ("lost", "This estimate is closed")):
            self.order.x_estimate_state = state
            for url in (self.order.get_portal_url(), f"/my/estimate/{self.order.id}/gallery?access_token={self.order.access_token}"):
                page = self.url_open(url)
                self.assertEqual(page.status_code, 200)
                self.assertIn(text, page.text)
                self.assertNotIn("1,100.00", page.text)
                self.assertNotIn("Patio door", page.text)
        self.assertEqual(self.url_open(f"/my/estimate/{self.order.id}/pdf?access_token={self.order.access_token}").status_code, 404)

    def test_office_previews_the_draft(self):
        url = self.order.get_portal_url()
        self.authenticate("admin", "admin")
        page = self.url_open(url)
        self.assertIn("Office preview", page.text)
        self.assertIn("1,100.00", page.text)
        self.assertNotIn("Approve estimate", page.text)

    def test_emailed_link_opens_even_if_sent_by_hand(self):
        """Cualquier correo que lleve el enlace deja el estimado enviado, también con "enviar más tarde"."""
        url = self.order.get_portal_url()
        self.order.message_post(body="Internal note")
        self.assertEqual(self.order.x_estimate_state, "draft")
        self.order.message_post(body=Markup('<a href="%s">Open</a>') % url, message_type="comment")
        self.assertEqual(self.order.x_estimate_state, "sent")
        self.assertIn("1,100.00", self.url_open(url).text)
