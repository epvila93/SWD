from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import SwdContractCase


@tagged("post_install", "-at_install", "swd")
class TestBillingPayments(SwdContractCase):

    def test_a05_combined_payment_single_income(self):
        main = self._signed(100000.0, [100], "Main")
        soffit = self._signed(29176.22, [100], "Soffits")
        permit = self._signed(8412.35, [100], "Permit")
        payment = self._payment(95488.57)
        for contract in (main, soffit, permit):
            ms = contract.x_milestone_ids
            amount = 57900.0 if contract == main else ms.x_amount
            self.env["swd.payment.allocation"].create({"x_payment_id": payment.id, "x_milestone_id": ms.id, "x_amount": amount})
        self.assertEqual(len(self.project.x_payment_ids), 1)
        self.assertAlmostEqual(payment.x_allocated_amount, 95488.57, places=2)
        self.assertAlmostEqual(self.project._swd_financials()["received"], 95488.57, places=2)

    def test_a07_cannot_apply_more_than_received(self):
        contract = self._signed(5000.0, [100])
        payment = self._payment(1000.0)
        with self.assertRaises(ValidationError):
            self.env["swd.payment.allocation"].create(
                {"x_payment_id": payment.id, "x_milestone_id": contract.x_milestone_ids.id, "x_amount": 1500.0})

    def test_a06_advance_not_counted_twice(self):
        contract = self._signed(20000.0, [40, 60])
        deposit = contract.x_milestone_ids.sorted("x_sequence")[0]
        payment = self._payment(8000.0)
        self.env["swd.payment.allocation"].create({"x_payment_id": payment.id, "x_milestone_id": deposit.id, "x_amount": 8000.0})
        self._invoice(deposit, 8000.0).action_post()
        self.assertEqual(contract.x_paid_amount, 8000.0)
        self.assertEqual(contract.x_balance, 12000.0)

    def test_a09_milestone_cannot_be_invoiced_twice(self):
        contract = self._signed(10000.0, [100])
        milestone = contract.x_milestone_ids
        milestone._swd_mark_condition_met()
        self._invoice(milestone, 10000.0).action_post()
        with self.assertRaises(UserError):
            self._invoice(milestone, 10000.0).action_post()

    def test_draft_contract_cannot_be_invoiced(self):
        contract = self._contract(1000.0, [100])
        with self.assertRaises(UserError):
            self._invoice(contract.x_milestone_ids, 1000.0).action_post()

    def test_a10_returned_payment_stops_counting(self):
        contract = self._signed(5000.0, [100])
        payment = self._payment(5000.0)
        self.env["swd.payment.allocation"].create(
            {"x_payment_id": payment.id, "x_milestone_id": contract.x_milestone_ids.id, "x_amount": 5000.0})
        payment.action_swd_mark_returned()
        self.assertEqual(contract.x_paid_amount, 0.0)
        self.assertEqual(len(payment.x_allocation_ids), 1)

    def test_payment_client_must_match(self):
        contract = self._signed(5000.0, [100])
        payment = self._payment(100.0, partner=self.other_client)
        with self.assertRaises(ValidationError):
            self.env["swd.payment.allocation"].create(
                {"x_payment_id": payment.id, "x_milestone_id": contract.x_milestone_ids.id, "x_amount": 100.0})

    def test_pending_cash_is_not_received(self):
        payment = self._payment(6000.0)
        payment.x_cash_state = "pending"
        self.assertEqual(self.project._swd_financials()["received"], 0.0)

    def test_eligibility_follows_condition(self):
        contract = self._signed(1000.0, [50, 50])
        final = contract.x_milestone_ids.sorted("x_sequence")[1]
        self.assertEqual(final.x_state, "planned")
        final._swd_mark_condition_met()
        self.assertEqual(final.x_state, "eligible")
