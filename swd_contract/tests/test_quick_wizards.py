from odoo.exceptions import UserError
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install", "swd")
class TestQuickWizards(TransactionCase):
    """Los diálogos cortos deben bastar para llegar de cliente nuevo a contrato firmado."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sales = new_test_user(cls.env, "swd_quick_sales", groups="base.group_user,swd_base.group_swd_sales")
        cls.template = cls.env.ref("swd_contract.terms_template_404020")

    def _client(self):
        wizard = self.env["swd.client.wizard"].with_user(self.sales).create({
            "x_name": "Quick Holdings, LLC", "x_is_company": True, "x_contact_name": "Ana Quick", "x_email": "ana@quick.test",
        })
        action = wizard.action_save_and_project()
        return self.env["res.partner"].browse(action["context"]["default_x_partner_id"])

    def _project(self, client, **vals):
        wizard = self.env["swd.project.wizard"].with_user(self.sales).create({
            "x_partner_id": client.id, "x_name": "Quick duplex", "x_street": "1 Quick St", "x_city": "Tampa",
            "x_amount": 20000.0, "x_template_id": self.template.id, "x_business_days": 30, **vals,
        })
        return self.env["project.project"].browse(wizard.action_create_project()["res_id"])

    def test_sales_goes_from_client_to_draft_contract(self):
        client = self._client()
        project = self._project(client)
        self.assertTrue(project.x_is_swd and project.x_code)
        self.assertEqual(project.x_property_id.x_partner_id, client)
        self.assertEqual(project.x_contract_ids.x_state, "draft")
        self.assertEqual(project.x_contract_ids.x_milestone_ids.mapped("x_amount"), [8000.0, 8000.0, 4000.0])
        self.assertEqual(project.x_fin_current, 0.0, "Un borrador no suma al valor contratado")

    def test_portal_access_goes_to_the_contact_not_invited(self):
        access = self._project(self._client()).x_portal_access_ids
        self.assertEqual(access.x_partner_id.name, "Ana Quick")
        self.assertFalse(access.x_user_id, "La invitación se envía aparte")

    def test_existing_property_is_reused(self):
        client = self._client()
        first = self._project(client)
        second = self._project(client, x_street=False, x_property_id=first.x_property_id.id, x_amount=0.0)
        self.assertEqual(second.x_property_id, first.x_property_id)
        self.assertFalse(second.x_contract_ids)

    def test_address_is_required(self):
        with self.assertRaises(UserError):
            self._project(self._client(), x_street=False)

    def test_change_order_proposes_main_contract_and_is_sent(self):
        project = self._project(self._client())
        contract = project.x_contract_ids
        contract.with_context(swd_skip_compliance=True, swd_skip_pdf=True).action_send()
        contract._swd_sign({"name": "Ana Quick", "channel": "paper"})
        view = "swd_contract.swd_change_order_view_form_quick"
        with Form(self.env["swd.change.order"].with_user(self.sales).with_context(
            default_x_pricing_mode="cost_plus"), view=view) as form:
            form.x_title = "Extra waterproofing"
            form.x_project_id = project
            form.x_direct_cost = 1000.0
            form.x_markup_percent = 15.0
        order = form.record
        self.assertEqual(order.x_contract_id, contract)
        order.with_context(swd_skip_pdf=True).action_send()
        self.assertEqual((order.x_state, order.x_amount), ("sent", 1150.0))

    def test_contract_can_be_negotiated_and_rejected(self):
        contract = self._project(self._client()).x_contract_ids
        contract.with_context(swd_skip_compliance=True, swd_skip_pdf=True).action_send()
        contract.action_negotiation()
        self.assertEqual(contract.x_state, "negotiation")
        contract.action_reject()
        self.assertEqual(contract.x_state, "rejected")

    def _outbox(self, partner):
        return self.env["mail.mail"].sudo().search([("recipient_ids", "in", partner.ids)])

    def test_contract_is_emailed_only_if_the_client_wants_it(self):
        send = {"swd_skip_compliance": True, "swd_skip_pdf": True}
        project = self._project(self._client())
        contact = project.x_portal_access_ids.x_partner_id
        project.x_contract_ids.with_context(**send).action_send()
        self.assertFalse(self._outbox(contact), "Sin preferencia no hay correo")
        contact.x_swd_email_docs = True
        project.x_contract_ids.with_user(self.sales).with_context(**send).action_send()
        # Sale el contrato y, como todavía no tiene usuario, también su invitación al portal.
        mails = self._outbox(contact)
        self.assertEqual(len(mails), 2)
        self.assertEqual(len(mails.filtered(lambda m: f"/my/swd/{project.id}/contracts" in m.body_html)), 1)

    def test_office_can_email_from_every_document(self):
        project = self._project(self._client()).with_user(self.sales).with_context(swd_skip_pdf=True, swd_skip_compliance=True)
        project.x_contract_ids.action_send()
        contact = project.x_portal_access_ids.x_partner_id
        for action in (project.action_swd_email_client(), project.x_contract_ids.action_email_client()):
            composer = self.env["mail.compose.message"].with_user(self.sales).with_context(**action["context"]).create({})
            self.assertEqual(composer.partner_ids, contact)
            self.assertIn("Quick duplex", composer.body + composer.subject)
            composer.action_send_mail()
        self.assertTrue(self._outbox(contact))
