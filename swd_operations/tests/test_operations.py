from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, tagged

from odoo.addons.swd_contract.tests.common import SwdContractCase


@tagged("post_install", "-at_install", "swd")
class TestOperations(SwdContractCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.contract = cls._signed(10000.0, [50, 50])
        cls.worker = cls.env["hr.employee"].create({"name": "Installer", "x_swd_day_rate": 350.0})

    def test_a13_shared_receipt_split_exactly(self):
        other = self._signed(2000.0, [100], "Other")
        entry = self.env["swd.cost.entry"].create({
            "x_description": "Receipt", "x_amount": 200.0, "x_category": "materials",
            "x_allocation_ids": [Command.create({"x_project_id": self.project.id, "x_contract_id": self.contract.id, "x_amount": 120.0}),
                                 Command.create({"x_project_id": self.project.id, "x_contract_id": other.id, "x_amount": 80.0})],
        })
        self.assertEqual(self.project.x_cost_actual, 200.0)
        with self.assertRaises(ValidationError):
            entry.x_allocation_ids[0].x_amount = 150.0
            entry._check_x_allocation_sum()

    def test_a15_rate_change_keeps_history(self):
        line = self.env["swd.labor.line"].create({"x_employee_id": self.worker.id, "x_project_id": self.project.id,
                                                  "x_date": "2026-12-07", "x_quantity": 1.0})
        self.worker.x_swd_day_rate = 375.0
        self.assertEqual(line.x_rate, 350.0)
        self.assertEqual(line.x_amount, 350.0)
        new_line = self.env["swd.labor.line"].create({"x_employee_id": self.worker.id, "x_project_id": self.project.id,
                                                      "x_date": "2026-12-14", "x_quantity": 1.0})
        self.assertEqual(new_line.x_rate, 375.0)

    def test_one_day_cannot_be_counted_twice(self):
        self.env["swd.labor.line"].create({"x_employee_id": self.worker.id, "x_project_id": self.project.id,
                                           "x_date": "2026-12-08", "x_quantity": 1.0})
        with self.assertRaises(ValidationError):
            self.env["swd.labor.line"].create({"x_employee_id": self.worker.id, "x_project_id": self.project.id,
                                               "x_date": "2026-12-08", "x_quantity": 1.0})

    def test_a17_revision_after_ordering_is_recorded(self):
        opening = self.env["swd.opening"].create({"x_code": "W01", "x_project_id": self.project.id, "x_state": "ordered",
                                                  "x_width_verified": 36.0})
        opening.x_width_verified = 37.5
        self.assertTrue(opening.x_revision_alert)
        self.assertTrue(any("36.0" in m.body and "37.5" in m.body for m in opening.message_ids), "El valor original se conserva")

    def test_size_is_written_from_the_measurements(self):
        opening = self.env["swd.opening"].create({"x_code": "W09", "x_project_id": self.project.id,
                                                  "x_width_estimated": 36, "x_height_estimated": 60})
        self.assertEqual(opening.x_size_label, '36" × 60"')
        opening.write({"x_width_verified": 36.5, "x_height_verified": 59.875})
        self.assertEqual(opening.x_size_label, '36½" × 59⅞"')

    def test_size_written_by_hand_is_kept(self):
        opening = self.env["swd.opening"].create({"x_code": "W10", "x_project_id": self.project.id, "x_size_label": "to confirm"})
        self.assertEqual(opening.x_size_label, "to confirm")

    def test_a23_submitted_permit_is_not_approved(self):
        permit = self.env["swd.permit"].create({"x_name": "Permit", "x_project_id": self.project.id})
        permit.action_submit()
        with self.assertRaises(UserError):
            permit.action_approve()
        self.assertEqual(permit.x_state, "submitted")

    def test_open_punch_item_blocks_only_its_milestone(self):
        first, final = self.contract.x_milestone_ids.sorted("x_sequence")
        final._swd_mark_condition_met()
        item = self.env["swd.punch.item"].create({"x_project_id": self.project.id, "x_description": "Caulk",
                                                  "x_blocking_milestone_id": final.id})
        self.assertEqual(final.x_state, "blocked")
        self.assertEqual(first.x_state, "eligible")
        item.x_state = "accepted"
        self.assertEqual(final.x_state, "eligible")

    def test_a20_completed_work_keeps_financial_status(self):
        self.project.x_physical_status = "completed"
        self.assertEqual(self.project.x_financial_status, "balance")

    def test_half_day_costs_half_the_day_rate(self):
        helper = self.env["hr.employee"].create({"name": "Helper", "x_swd_day_rate": 200.0})
        days = [("2026-12-01", "day"), ("2026-12-02", "day"), ("2026-12-03", "half_day")]
        lines = self.env["swd.labor.line"].create([
            {"x_employee_id": helper.id, "x_project_id": self.project.id, "x_date": d, "x_unit": u, "x_quantity": 1.0}
            for d, u in days
        ])
        self.assertEqual(sum(lines.mapped("x_amount")), 500.0)

    def test_bill_without_po_counts_on_its_contract(self):
        """Una factura de proveedor sin orden de compra cuenta como costo del contrato elegido."""
        vendor = self.env["res.partner"].create({"name": "Hardware store"})
        bill = self.env["account.move"].create({
            "move_type": "in_invoice", "partner_id": vendor.id, "invoice_date": "2026-12-10",
            "x_project_id": self.project.id,
            "invoice_line_ids": [Command.create({"name": "Anchors and sealant", "quantity": 1, "price_unit": 430.0,
                                                 "x_cost_contract_id": self.contract.id, "tax_ids": [Command.clear()]})],
        })
        bill.action_post()
        self.contract.invalidate_recordset(["x_cost_actual"])
        self.assertEqual(self.contract.x_cost_actual, 430.0)

    def test_progress_stays_between_0_and_100(self):
        with self.assertRaises(ValidationError):
            self.env["swd.trade.progress"].create({"x_project_id": self.project.id, "x_name": "Stucco", "x_progress": 120.0})

    def test_approved_labor_is_frozen(self):
        line = self.env["swd.labor.line"].create({"x_employee_id": self.worker.id, "x_project_id": self.project.id,
                                                  "x_date": "2026-12-21", "x_quantity": 1.0})
        line.action_approve()
        with self.assertRaises(UserError):
            line.x_quantity = 2.0
        with self.assertRaises(UserError):
            line.x_state = "paid"

    def test_estimate_marks_become_openings(self):
        """Las ventanas del estimado llegan al proyecto listas para medir, sin volver a escribirlas ni duplicarlas."""
        product = self.env["product.product"].create({
            "name": "Slider", "type": "consu", "default_code": "T-SGD", "x_is_swd_system": True, "standard_price": 700.0})
        self.env["swd.opening"].create({"x_code": "W01", "x_project_id": self.project.id})
        order = self.env["sale.order"].create({
            "x_is_estimate": True, "partner_id": self.client.id, "x_title": "Doors", "x_project_id": self.project.id,
            "order_line": [Command.create({"product_id": product.id, "name": "Patio", "x_opening_ref": ref, "product_uom_qty": 2,
                                           "price_unit": 1000.0, "tax_ids": [Command.clear()]}) for ref in ("W01", "D01")]})
        order.action_confirm()
        self.assertFalse(self.env["stock.picking"].search([("origin", "=", order.name)]), "Aprobar no despacha")
        self.env["swd.estimate.wizard"].browse(order.action_swd_convert()["res_id"]).action_convert()
        self.assertEqual(sorted(self.project.x_opening_ids.mapped("x_code")), ["D01", "W01"])
        door = self.project.x_opening_ids.filtered(lambda o: o.x_code == "D01")
        self.assertEqual((door.x_system, door.x_quantity, door.x_unit_cost, door.x_state), ("T-SGD", 2, 700.0, "to_measure"))
        self.assertEqual(door.x_contract_id, order.x_contract_id)

    def test_expense_from_the_project_needs_no_allocation(self):
        context = self.project.action_swd_add_expense()["context"]
        view = "swd_operations.swd_cost_entry_view_form_quick"
        with Form(self.env["swd.cost.entry"].with_context(**context), view=view) as form:
            form.x_description = "Sealant"
            form.x_amount = 157.25
        self.assertEqual(form.record.x_allocation_ids.x_project_id, self.project)
        self.assertEqual(self.project.x_cost_actual, 157.25)
