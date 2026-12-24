from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged

from .common import SKIP, SwdContractCase


@tagged("post_install", "-at_install", "swd")
class TestEstimates(SwdContractCase):
    """El estimado vive sin proyecto y, al aprobarse, se convierte una sola vez sin volver a escribir nada."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sales = new_test_user(cls.env, "swd_est_sales", groups="base.group_user,swd_base.group_swd_sales")
        cls.template = cls.env.ref("swd_contract.terms_template_404020")

    def _estimate(self, fee=0.0, **vals):
        work = self.env.ref("swd_contract.product_swd_work")
        rows = [("W01", "Window", 4, 1850.0, False), ("", "Installation", 1, 2600.0, False), ("", "City permit", 1, 500.0, True)]
        order = self.env["sale.order"].with_user(self.sales).with_context(**SKIP).create({
            "x_is_estimate": True, "partner_id": self.client.id, "x_title": "Impact windows", "x_fee_percent": fee,
            "x_property_id": self.project.x_property_id.id, "x_template_id": self.template.id,
            "order_line": [Command.create({"product_id": work.id, "x_opening_ref": ref, "name": name, "product_uom_qty": qty,
                                           "price_unit": price, "x_no_fee": no_fee}) for ref, name, qty, price, no_fee in rows]
            + [Command.create({"display_type": "line_note", "name": "Option: low-E <b>glass</b>"})], **vals})
        return order

    def _convert(self, order, **vals):
        order.action_swd_mark_sent()
        order.action_confirm()
        wizard = self.env["swd.estimate.wizard"].with_user(self.sales).browse(order.action_swd_convert()["res_id"])
        wizard.write(vals)
        wizard.with_context(**SKIP).action_convert()
        return order

    def test_new_estimate_needs_no_project(self):
        action = self.env.ref("swd_contract.action_swd_estimate")
        self.assertNotIn("x_project_id", action.domain)
        order = self._estimate()
        self.assertFalse(order.x_project_id)
        self.assertEqual((order.x_estimate_state, order.amount_total), ("draft", 10500.0))

    def test_form_writes_free_lines(self):
        view = "swd_contract.sale_order_view_form_swd_estimate"
        with Form(self.env["sale.order"].with_user(self.sales).with_context(default_x_is_estimate=True), view=view) as form:
            form.partner_id = self.client
            form.x_title = "Fence"
            form.x_fee_percent = 20.0
            with form.order_line.new() as line:
                line.name = "Panels"
                line.product_uom_qty = 525
                line.product_uom_id = self.env.ref("uom.product_uom_square_foot")
                line.price_unit = 20.0
            self.assertEqual(form.x_estimate_total, 12600.0)
        order = form.record
        self.assertEqual((order.order_line[0].name, order.order_line[0].price_unit, order.amount_total), ("Panels", 20.0, 12600.0))

    def test_fee_follows_the_lines(self):
        order = self._estimate(fee=10.0)
        fee = order.order_line.filtered("x_is_fee")
        self.assertEqual((fee.price_unit, order.amount_total), (1000.0, 11500.0), "El permiso va al costo, sin honorario")
        order.write({"order_line": [Command.update(order.order_line[1].id, {"price_unit": 3600.0})]})
        self.assertEqual((fee.price_unit, order.amount_total), (1100.0, 12600.0))
        order.x_fee_percent = 0.0
        self.assertFalse(order.order_line.filtered("x_is_fee"))

    def test_sent_estimate_is_followed_up(self):
        order = self._estimate()
        order.action_swd_mark_sent()
        self.assertEqual(order.activity_ids.user_id, order.user_id)
        order.action_confirm()
        self.assertFalse(order.activity_ids)

    def test_sending_again_keeps_one_reminder(self):
        order = self._estimate()
        manual = order.activity_schedule("mail.mail_activity_data_call", summary="Llamar por el color")
        manual.automated = False
        order._swd_schedule_follow_up()
        order._swd_schedule_follow_up()
        self.assertEqual(len(order.activity_ids - manual), 1)
        self.assertTrue(manual.exists())

    def test_email_marks_it_as_sent(self):
        order = self._estimate()
        self.assertTrue(order.name.startswith("EST-"))
        self.client.email = "client@quick.test"
        action = order.action_swd_send()
        composer = self.env["mail.compose.message"].with_user(self.sales).with_context(**action["context"], swd_skip_pdf=True).create({})
        self.assertIn("Impact windows", composer.subject)
        self.assertIn("/my/", composer.body)
        composer.action_send_mail()
        self.assertEqual(order.x_estimate_state, "sent")
        self.assertTrue(order.activity_ids)

    def test_becomes_a_new_project(self):
        order = self._convert(self._estimate(fee=10.0))
        contract = order.x_contract_id
        self.assertEqual(order.x_estimate_state, "converted")
        self.assertNotEqual(order.x_project_id, self.project)
        self.assertEqual((order.x_project_id.name, order.x_project_id.x_property_id), ("Impact windows", self.project.x_property_id))
        self.assertEqual((contract.x_state, contract.x_contract_type, contract.x_proposed_amount), ("draft", "main", 11500.0))
        self.assertEqual(contract.x_milestone_ids.mapped("x_amount"), [4600.0, 4600.0, 2300.0])
        self.assertIn("low-E &lt;b&gt;", contract.x_scope_html, "La nota pasa como texto, sin interpretarse como HTML")
        contract.action_send()
        contract._swd_sign({"name": "Owner", "channel": "paper"})
        self.assertEqual(contract.x_signed_amount, order.amount_total)

    def test_becomes_an_additional_contract(self):
        self._signed(1000.0, [100])
        order = self._convert(self._estimate(x_project_id=self.project.id))
        self.assertEqual((order.x_contract_id.x_project_id, order.x_contract_id.x_contract_type), (self.project, "additional"))

    def test_becomes_a_change_order(self):
        main = self._signed(1000.0, [100])
        order = self._convert(self._estimate(fee=10.0, x_project_id=self.project.id), x_mode="change_order")
        change = order.x_change_order_id
        self.assertEqual((change.x_contract_id, change.x_amount, change.x_fee_amount), (main, 11500.0, 1000.0))
        self.assertEqual(sum(change.x_milestone_ids.mapped("x_amount")), 11500.0)
        change.action_send()
        change._swd_sign({"name": "Owner", "channel": "paper"})
        self.assertEqual(main.x_current_value, 12500.0)

    def test_converts_only_once(self):
        order = self._convert(self._estimate())
        contracts = self.env["swd.contract"].search_count([])
        self.assertEqual(order.action_swd_convert()["res_id"], order.x_contract_id.id)
        self.assertEqual(self.env["swd.contract"].search_count([]), contracts)
        for method in ("action_swd_reopen", "action_swd_lost"):
            with self.assertRaises(UserError):
                getattr(order, method)()

    def test_draft_cannot_be_converted(self):
        with self.assertRaises(UserError):
            self._estimate().action_swd_convert()

    def test_other_client_project_is_rejected(self):
        other = self.env["project.project"].create({"name": "Other", "x_is_swd": True, "partner_id": self.other_client.id})
        with self.assertRaises(UserError):
            self._convert(self._estimate(), x_mode="contract", x_project_id=other.id)

    def test_discount_and_tax_keep_the_total(self):
        tax = self.env["account.tax"].create({"name": "FL 7", "amount": 7.0, "type_tax_use": "sale"})
        self._signed(1000.0, [100])
        for mode, field in (("contract", "x_contract_id"), ("change_order", "x_change_order_id")):
            order = self._estimate(fee=10.0, x_project_id=self.project.id)
            order.order_line[0].write({"discount": 5.0, "tax_ids": [Command.set(tax.ids)]})
            order._swd_sync_fee_line()
            total = order.amount_total
            self._convert(order, x_mode=mode)
            record = order[field]
            self.assertAlmostEqual(record[{"contract": "x_proposed_amount"}.get(mode, "x_amount")], total, places=2)

    def test_quick_property_from_text(self):
        prop_id, _name = self.env["swd.property"].with_context(default_x_partner_id=self.client.id).name_create("12 Palm St, Jupiter, 33458")
        prop = self.env["swd.property"].browse(prop_id)
        self.assertEqual((prop.x_street, prop.x_city, prop.x_zip, prop.x_partner_id), ("12 Palm St", "Jupiter", "33458", self.client))


@tagged("post_install", "-at_install", "swd")
class TestExtraWork(SwdContractCase):
    """Honorario sobre líneas visibles, tope por contrato y trabajo extra en un solo paso."""

    def _extra(self, **vals):
        return self.env["swd.extra.wizard"].create({
            "x_project_id": self.project.id, "x_title": "Tile, A/C and gutters", "x_approved_by": "Owner", "x_channel": "email",
            "x_line_ids": [Command.create({"x_name": n, "x_quantity": q, "x_price_unit": p, "x_no_fee": f}) for n, q, p, f in (
                ("Gutters", 1, 5200.0, False), ("Helper", 1, 300.0, True), ("Credit — owner materials", 1, -950.0, True))],
            "x_fee_percent": 15.0, **vals})

    def test_extra_creates_agreement_and_detailed_invoice(self):
        move = self.env["account.move"].browse(self._extra().action_confirm()["res_id"])
        self.assertEqual((move.state, move.amount_total), ("draft", 5330.0))
        self.assertEqual(move.invoice_line_ids.mapped("price_subtotal"), [5200.0, 300.0, -950.0, 780.0])
        contract = self.project.x_contract_ids
        self.assertEqual((contract.x_state, contract.x_signed_channel, contract.x_current_value), ("signed", "email", 5330.0))
        move.action_post()
        self.assertEqual(contract.x_milestone_ids.x_state, "invoiced")
        self.assertEqual(contract.x_invoiced_amount, 5330.0)

    def test_extra_without_invoice_waits_ready(self):
        self._extra(x_invoice=False).action_confirm()
        self.assertEqual(self.project.x_contract_ids.x_milestone_ids.x_state, "eligible")
        self.assertFalse(self.project.x_client_invoice_ids)

    def test_extra_must_be_positive(self):
        wizard = self._extra()
        wizard.x_line_ids[0].x_price_unit = 100.0
        with self.assertRaises(UserError):
            wizard.action_confirm()

    def test_fee_over_visible_lines(self):
        contract = self._contract(45000.0, [75, 25], "Fence")
        contract.x_fee_percent = 20.0
        self.assertEqual((contract.x_fee_amount, contract.x_proposed_amount), (9000.0, 54000.0))
        self.assertEqual(contract.x_milestone_ids.mapped("x_amount"), [40500.0, 13500.0])
        contract.action_send()
        with self.assertRaises(UserError):
            contract.x_fee_percent = 25.0

    def test_change_order_lines_plus_fee(self):
        contract = self._signed(1000.0, [100])
        order = self._change_order(contract, 15800.0, state="draft")
        order.write({"x_pricing_mode": "cost_plus", "x_markup_percent": 15.0})
        self.assertEqual((order.x_fee_amount, order.x_amount), (2370.0, 18170.0))
        order.action_send()
        self.assertIn("2,370.00", order.x_version_ids.x_snapshot_html)

    def test_cap_belongs_to_the_contract(self):
        contract = self._contract(1000.0, [100])
        contract.x_markup_cap = 10.0
        contract.action_send()
        contract._swd_sign({"name": "Owner", "channel": "paper"})
        order = self._change_order(contract, 100.0, state="draft")
        order.write({"x_pricing_mode": "cost_plus", "x_markup_percent": 12.0})
        self.assertTrue(order.x_markup_warning)
        order.x_markup_percent = 10.0
        self.assertFalse(order.x_markup_warning)
