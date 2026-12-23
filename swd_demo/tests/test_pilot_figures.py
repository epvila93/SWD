from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "swd")
class TestPilotFigures(TransactionCase):
    """A08/A11: the pilot reproduces its expected totals from real records."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].search([("name", "=like", "19 Sandpiper Curve%")], limit=1)

    def test_a11_pilot_totals(self):
        fin = self.project._swd_financials()
        self.assertAlmostEqual(fin["current"], 680502.90, places=2)
        self.assertAlmostEqual(fin["applied"], 593102.90, places=2)
        self.assertAlmostEqual(fin["contract_balance"], 87400.00, places=2)

    def test_a08_eligible_invoice_and_fence_outside(self):
        fin = self.project._swd_financials()
        self.assertAlmostEqual(fin["eligible"], 73900.00, places=2)
        fence = self.project.x_contract_ids.filtered(lambda c: c.x_title == "Fence")
        final = fence.x_milestone_ids.sorted("x_sequence")[-1]
        self.assertEqual(final.x_state, "planned")
        self.assertAlmostEqual(final.x_remaining_amount, 13500.00, places=2)

    def test_a05_combined_wire(self):
        payment = self.env["account.payment"].search([("x_project_id", "=", self.project.id), ("amount", "=", 95488.57)])
        self.assertEqual(len(payment), 1)
        self.assertEqual(len(payment.x_allocation_ids), 3)

    def test_a04_roofing_credit(self):
        roofing = self.project.x_contract_ids.filtered(lambda c: c.x_title == "Roofing")
        self.assertEqual((roofing.x_signed_amount, roofing.x_adjustment_amount, roofing.x_current_value),
                         (46000.0, -4500.0, 41500.0))

    def test_a01_second_property_kept_apart(self):
        owner = self.project.partner_id
        files = self.env["project.project"].search([("partner_id", "=", owner.id), ("x_is_swd", "=", True)])
        self.assertEqual(len(files), 2)
        other = files - self.project
        self.assertAlmostEqual(other._swd_financials()["current"], 1850.0, places=2)
