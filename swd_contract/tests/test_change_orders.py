from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import SwdContractCase


@tagged("post_install", "-at_install", "swd")
class TestChangeOrders(SwdContractCase):

    def test_a03_only_approved_changes_count_once(self):
        contract = self._signed(20000.0, [40, 40, 20])
        self._change_order(contract, 1500.0, state="draft")
        approved = self._change_order(contract, 3000.0)
        self.assertEqual(contract.x_current_value, 23000.0)
        with self.assertRaises(UserError):
            approved._swd_sign({"name": "Owner"})
        self.assertEqual(contract.x_current_value, 23000.0)

    def test_a04_credit_keeps_original_and_net(self):
        contract = self._signed(46000.0, [35, 50, 15])
        credit = self.env["swd.adjustment"].create({
            "x_contract_id": contract.id, "x_name": "Material credit", "x_amount": -4500.0,
            "x_milestone_id": contract.x_milestone_ids.sorted("x_sequence")[1].id,
        })
        credit.action_approve()
        self.assertEqual(contract.x_signed_amount, 46000.0)
        self.assertEqual(contract.x_adjustment_amount, -4500.0)
        self.assertEqual(contract.x_current_value, 41500.0)
        self.assertEqual(sum(contract.x_milestone_ids.mapped("x_net_amount")), 41500.0)

    def test_a19_superseded_version_cannot_be_signed(self):
        contract = self._signed(10000.0, [100])
        first = self._change_order(contract, 5400.0, state="sent")
        revision = self.env["swd.change.order"].browse(first.action_new_revision()["res_id"])
        self.assertEqual(first.x_state, "superseded")
        with self.assertRaises(UserError):
            first._swd_sign({"name": "Owner"})
        revision.action_send()
        revision._swd_sign({"name": "Owner"})
        self.assertEqual(contract.x_co_amount, 5400.0)
        active = contract.x_project_id.x_active_milestone_ids
        self.assertTrue(first.x_milestone_ids)
        self.assertFalse(first.x_milestone_ids & active, "Una revisión sustituida no se muestra como cobro")

    def test_approval_creates_schedule_once(self):
        contract = self._signed(10000.0, [100])
        order = self._change_order(contract, 2000.0)
        self.assertEqual(len(order.x_milestone_ids), 1)
        self.assertIn(order.x_milestone_ids, order.x_project_id.x_active_milestone_ids)
        self.assertTrue(order.x_milestone_ids.x_is_active)
        self.assertEqual(order.x_milestone_ids.x_amount, 2000.0)

    def test_credit_rules(self):
        """Un crédito es negativo, va ligado a un hito y queda congelado al aprobarse."""
        contract = self._signed(20000.0, [50, 50])
        milestone = contract.x_milestone_ids.sorted("x_sequence")[0]
        with self.assertRaises(ValidationError):
            self.env["swd.adjustment"].create({"x_contract_id": contract.id, "x_name": "Wrong sign", "x_amount": 500.0,
                                               "x_milestone_id": milestone.id})
        no_milestone = self.env["swd.adjustment"].create({"x_contract_id": contract.id, "x_name": "Loose", "x_amount": -100.0})
        with self.assertRaises(UserError):
            no_milestone.action_approve()
        credit = self.env["swd.adjustment"].create({"x_contract_id": contract.id, "x_name": "Glass credit",
                                                    "x_amount": -500.0, "x_milestone_id": milestone.id})
        credit.action_approve()
        with self.assertRaises(UserError):
            credit.x_amount = -50.0
        self.assertEqual(contract.x_current_value, 19500.0)
