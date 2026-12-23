import re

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

    def test_draft_is_not_visible(self):
        self.assertEqual(self.url_open(self.order.get_portal_url()).status_code, 404)
