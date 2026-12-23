from odoo.tests import Form, tagged

from .common import SwdContractCase


@tagged("post_install", "-at_install", "swd")
class TestDialogForms(SwdContractCase):
    """Los diálogos se prueban con Form: guarda como el navegador, que descarta los campos de solo lectura."""

    def _open(self, action):
        return Form(self.env[action["res_model"]].with_context(**action["context"]))

    def test_invoice_and_payment_are_saved_from_the_dialog(self):
        contract = self._signed(1000.0, [40, 60])
        with self._open(self.project.action_swd_invoice_wizard()) as form:
            with form.x_line_ids.edit(0) as line:
                line.x_include = True
        invoice = self.env["account.move"].browse(form.record.action_create_invoice()["res_id"])
        self.assertEqual(invoice.amount_total, 400.0)
        invoice.action_post()
        with self._open(self.project.action_swd_record_payment()) as form:
            form.x_amount = 400.0
            form.x_cash_state = "confirmed"
            with form.x_line_ids.edit(0) as line:
                line.x_full = True
            with form.x_line_ids.edit(0) as line:
                self.assertEqual(line.x_amount, 400.0)
        form.record.action_confirm()
        self.assertEqual(contract.x_paid_amount, 400.0)
        self.assertEqual(invoice.amount_residual, 0.0, "El cliente no debe verla abierta después de pagar")


@tagged("post_install", "-at_install", "swd")
class TestPaymentSettlesInvoice(SwdContractCase):
    """Lo aplicado a un hito salda su factura, y solo por ese monto."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.contract = cls._signed(1000.0, [40, 60])
        cls.first, cls.second = cls.contract.x_milestone_ids
        cls.second._swd_mark_condition_met()

    def _posted(self, milestone, amount):
        invoice = self._invoice(milestone, amount)
        invoice.action_post()
        return invoice

    def _allocate(self, payment, milestone, amount, invoice=None):
        return self.env["swd.payment.allocation"].create({
            "x_payment_id": payment.id, "x_milestone_id": milestone.id, "x_amount": amount,
            "x_invoice_id": invoice.id if invoice else False,
        })

    def test_only_the_applied_amount_is_settled(self):
        first, second = self._posted(self.first, 400.0), self._posted(self.second, 600.0)
        payment = self._payment(500.0)
        self._allocate(payment, self.second, 200.0, second)
        self.assertEqual((first.amount_residual, second.amount_residual), (400.0, 400.0))
        self._allocate(payment, self.first, 300.0, first)
        self.assertEqual((first.amount_residual, second.amount_residual), (100.0, 400.0))

    def test_unverified_check_settles_when_confirmed_and_reopens_if_returned(self):
        invoice = self._posted(self.first, 400.0)
        payment = self._payment(400.0)
        payment.x_cash_state = "pending"
        self._allocate(payment, self.first, 400.0, invoice)
        self.assertEqual(invoice.amount_residual, 400.0)
        payment.action_swd_confirm_cash()
        self.assertEqual(invoice.amount_residual, 0.0)
        payment.action_swd_mark_returned()
        self.assertEqual(invoice.amount_residual, 400.0)

    def test_advance_settles_the_later_invoice(self):
        self._allocate(self._payment(400.0), self.first, 400.0)
        self.assertEqual(self._posted(self.first, 400.0).amount_residual, 0.0)

    def test_reversal_reopens_the_invoice(self):
        invoice = self._posted(self.first, 400.0)
        allocation = self._allocate(self._payment(400.0), self.first, 400.0, invoice)
        allocation._swd_reverse("Wrong agreement")
        self.assertEqual(invoice.amount_residual, 400.0)
