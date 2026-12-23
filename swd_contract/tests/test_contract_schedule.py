from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import SwdContractCase


@tagged("post_install", "-at_install", "swd")
class TestContractSchedule(SwdContractCase):

    def test_a02_signing_40_40_20_freezes_version(self):
        contract = self._signed(20000.0, [40, 40, 20])
        amounts = contract.x_milestone_ids.sorted("x_sequence").mapped("x_amount")
        self.assertEqual(amounts, [8000.0, 8000.0, 4000.0])
        self.assertEqual(contract.x_signed_amount, 20000.0)
        self.assertEqual(contract.x_version_ids.filtered(lambda v: v.x_state == "accepted").x_amount, 20000.0)
        with self.assertRaises(UserError):
            contract.x_line_ids.write({"x_price_unit": 25000.0})

    def test_rounding_absorbed_by_last_percent(self):
        contract = self._signed(72940.55, [60, 40])
        self.assertEqual(sum(contract.x_milestone_ids.mapped("x_amount")), 72940.55)

    def test_schedule_must_match_total(self):
        contract = self._contract(1000.0, [50, 30])
        with self.assertRaises(UserError):
            contract.action_send()

    def test_signing_twice_is_blocked(self):
        contract = self._signed(1000.0, [100])
        with self.assertRaises(UserError):
            contract._swd_sign({"name": "Owner"})

    def test_draft_contract_has_no_value(self):
        contract = self._contract(5000.0, [100])
        self.assertEqual(contract.x_current_value, 0.0)
        self.assertFalse(contract.x_milestone_ids.x_is_active)

    def test_rejected_option_does_not_increase_value(self):
        contract = self._contract(1000.0, [100])
        contract.write({"x_line_ids": [(0, 0, {"x_name": "Option", "x_price_unit": 500.0, "x_is_optional": True})]})
        self.assertEqual(contract.x_proposed_amount, 1000.0)
