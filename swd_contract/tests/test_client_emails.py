import re

from odoo.tests import tagged

from .common import SwdContractCase


@tagged("post_install", "-at_install", "swd")
class TestClientEmails(SwdContractCase):
    """Correos al cliente: imagen de la empresa, enlaces al portal y documento en su idioma."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.client.write({"email": "client@mail.test", "x_swd_email_docs": True})
        cls.access = cls.env["swd.portal.access"].create({"x_project_id": cls.project.id, "x_partner_id": cls.client.id})

    def _send(self, action):
        self.env["mail.compose.message"].with_context(**action["context"]).create({})._action_send_mail()
        return self._outbox()[:1]

    def _outbox(self):
        return self.env["mail.mail"].sudo().search([("recipient_ids", "in", self.client.ids)], order="id desc")

    def _check_brand(self, mail, path):
        self.assertIn(f"/logo.png?company={self.env.company.id}", mail.body_html)
        self.assertNotIn("Powered by", mail.body_html)
        self.assertNotIn("/mail/view", mail.body_html)
        links = re.findall(r'href="(http[^"]+)"', mail.body_html)
        self.assertTrue(any(path in link for link in links), links)

    def _posted_invoice(self):
        contract = self._signed(1000.0, [50.0, 50.0])
        invoice = self._invoice(contract.x_milestone_ids[0], 500.0)
        invoice.action_post()
        return invoice

    def test_invoice_uses_our_email(self):
        invoice = self._posted_invoice()
        self.env["mail.mail"].sudo().search([]).unlink()
        mail = self._send(invoice.with_context(swd_skip_pdf=True).action_invoice_sent())
        self._check_brand(mail, f"/my/swd/{self.project.id}/payments")
        self.assertIn("500.00", mail.body_html)
        self.assertTrue(invoice.is_move_sent)

    def test_invoice_without_project_keeps_the_standard_dialog(self):
        invoice = self.env["account.move"].create({
            "move_type": "out_invoice", "partner_id": self.client.id, "invoice_line_ids": [(0, 0, {"name": "x", "price_unit": 5})],
        })
        invoice.action_post()
        self.assertNotEqual(invoice.action_invoice_sent()["res_model"], "mail.compose.message")

    def test_receipt_email(self):
        payment = self._payment(250.0)
        mail = self._send(payment.with_context(swd_skip_pdf=True).action_swd_email_receipt())
        self._check_brand(mail, f"/my/swd/{self.project.id}/payments")
        self.assertIn("250.00", mail.body_html)

    def test_first_document_also_creates_the_access(self):
        """Quien no tiene usuario recibe primero cómo crear su contraseña; el siguiente envío ya no lo repite."""
        self.assertFalse(self.client.user_ids)
        self._contract(1000.0, [100.0]).with_context(swd_no_email=False).action_send()
        self.assertTrue(self.client.user_ids)
        bodies = " ".join(self._outbox().mapped("body_html"))
        self.assertIn("signup", bodies)
        self.assertIn("create your password", bodies)
        self._send(self.project.with_context(swd_skip_pdf=True).action_swd_email_client())
        self.assertNotIn("create your password", self._outbox()[:1].body_html)

    def test_opening_the_dialog_invites_nobody(self):
        self.project.with_context(swd_skip_pdf=True).action_swd_email_client()
        self.assertFalse(self.client.user_ids)

    def test_document_follows_the_client_language(self):
        self.env["res.lang"]._activate_lang("es_US")
        self.env["ir.module.module"]._load_module_terms(["swd_contract"], ["es_US"])
        contract = self._contract(1000.0, [100.0])
        for lang, text in (("en_US", "Payment schedule"), ("es_US", "Calendario de pagos")):
            self.client.lang = lang
            html = self.env["ir.actions.report"]._render_qweb_html("swd_contract.report_swd_contract", contract.ids)[0].decode()
            self.assertIn(text, html)
