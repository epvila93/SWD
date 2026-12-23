from collections import defaultdict

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

COUNTED_LABOR = ("approved", "paid")
NOTE_GROUPS = "swd_base.group_swd_site_manager,swd_base.group_swd_accounting"


class ProjectProject(models.Model):
    _inherit = "project.project"

    x_opening_ids = fields.One2many("swd.opening", "x_project_id", string="Openings")
    x_permit_ids = fields.One2many("swd.permit", "x_project_id", string="Permits & approvals")
    x_punch_ids = fields.One2many("swd.punch.item", "x_project_id", string="Punch list")
    x_trade_ids = fields.One2many("swd.trade.progress", "x_project_id", string="Progress by trade")
    x_update_ids = fields.One2many("swd.project.update", "x_project_id", string="Timeline")
    x_warranty_start = fields.Date(string="Warranty starts")
    x_warranty_product_years = fields.Integer(string="Product warranty (years)")
    x_warranty_labor_years = fields.Integer(string="Workmanship warranty (years)")
    x_warranty_product_end = fields.Date(compute="_compute_x_warranty_end", string="Product warranty until")
    x_warranty_labor_end = fields.Date(compute="_compute_x_warranty_end", string="Workmanship warranty until")
    x_document_ids = fields.One2many("ir.attachment", "x_swd_project_id", string="Documents & photos")
    x_cost_allocation_ids = fields.One2many("swd.cost.allocation", "x_project_id", string="Cost allocations")
    x_labor_ids = fields.One2many("swd.labor.line", "x_project_id", string="Labor")
    x_purchase_ids = fields.One2many("purchase.order", "x_project_id", string="Purchase orders")

    x_cost_actual = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Actual cost")
    x_cost_committed = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Open commitments")
    x_cost_to_complete = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Estimated to complete")
    x_cost_final = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Estimated final cost")
    x_cost_budget = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Initial budget")
    x_profit_projected = fields.Monetary(groups="swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Projected profit")
    x_margin_projected = fields.Float(groups="swd_base.group_swd_accounting", compute="_compute_x_profit", string="Projected margin %")
    x_cash_out = fields.Monetary(groups="swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Disbursed")
    x_cash_flow = fields.Monetary(groups="swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Project cash flow")
    x_physical_progress = fields.Float(compute="_compute_x_physical_progress", compute_sudo=True, string="Weighted progress %")
    x_progress_incomplete = fields.Boolean(compute="_compute_x_physical_progress", compute_sudo=True, string="Progress incomplete")
    x_client_note_ids = fields.One2many("swd.client.note", "x_project_id", string="Client notes", groups=NOTE_GROUPS)
    x_note_count = fields.Integer(compute="_compute_x_note_count", groups=NOTE_GROUPS, string="Client note count")
    x_opening_count = fields.Integer(compute="_compute_x_ops_counts", compute_sudo=True, string="Opening count")
    x_open_punch_count = fields.Integer(compute="_compute_x_ops_counts", compute_sudo=True, string="Open punch count")
    x_pending_permit_count = fields.Integer(compute="_compute_x_ops_counts", compute_sudo=True, string="Pending permit count")
    x_financial_status = fields.Selection(
        [("none", "No agreements"), ("balance", "Balance pending"), ("paid", "Fully paid"), ("credit", "Credit in favor")],
        compute="_compute_x_financial_status", compute_sudo=True, groups="swd_base.group_swd_sales,swd_base.group_swd_accounting", string="Financial status",
    )

    @api.depends("x_warranty_start", "x_warranty_product_years", "x_warranty_labor_years")
    def _compute_x_warranty_end(self):
        for project in self:
            start, product, labor = project.x_warranty_start, project.x_warranty_product_years, project.x_warranty_labor_years
            project.x_warranty_product_end = start + relativedelta(years=product) if start and product else False
            project.x_warranty_labor_end = start + relativedelta(years=labor) if start and labor else False

    def _compute_x_ops_counts(self):
        for project in self:
            project.x_opening_count = sum(project.x_opening_ids.mapped("x_quantity"))
            project.x_open_punch_count = len(project.x_punch_ids.filtered(lambda p: p.x_state in ("open", "in_progress")))
            project.x_pending_permit_count = len(project.x_permit_ids.filtered(lambda p: p.x_state not in ("approved",)))

    def _compute_x_financial_status(self):
        for project in self:
            balance = project.x_fin_contract_balance
            if not project.x_fin_current:
                project.x_financial_status = "none"
            elif balance < -0.005:
                project.x_financial_status = "credit"
            elif balance > 0.005:
                project.x_financial_status = "balance"
            else:
                project.x_financial_status = "paid"

    # ------------------------------------------------------------------
    # Costs: commitment (PO) ≠ cost (bill / receipt) ≠ cash (payment)
    # ------------------------------------------------------------------
    def _swd_cost_breakdown(self, contract=None):
        self.ensure_one()
        allocations = self.x_cost_allocation_ids
        labor = self.x_labor_ids.filtered(lambda l: l.x_state in COUNTED_LABOR)
        bill_lines = self._swd_vendor_bill_lines()
        po_lines = self.x_purchase_ids.order_line
        if contract:
            allocations = allocations.filtered(lambda a: a.x_contract_id == contract)
            labor = labor.filtered(lambda l: l.x_contract_id == contract)
            bill_lines = bill_lines.filtered(lambda l: l.x_cost_contract_id == contract)
            po_lines = po_lines.filtered(lambda l: l.order_id.x_contract_id == contract)
        bills = sum(l.price_subtotal * (-1 if l.move_id.move_type == "in_refund" else 1) for l in bill_lines)
        return {
            "actual": sum(allocations.mapped("x_signed_amount")) + sum(labor.mapped("x_amount")) + bills,
            "committed": sum(po_lines.mapped("x_commitment_open")),
            "by_category": self._swd_cost_by_category(allocations, labor, bills),
        }

    def _swd_vendor_bill_lines(self):
        return self.env["account.move.line"].search(
            [
                ("x_project_id", "=", self.id),
                ("parent_state", "=", "posted"),
                ("move_id.move_type", "in", ("in_invoice", "in_refund")),
                ("display_type", "=", "product"),
            ]
        )

    @staticmethod
    def _swd_cost_by_category(allocations, labor, bills):
        result = defaultdict(float)
        for allocation in allocations:
            result[allocation.x_category] += allocation.x_signed_amount
        result["labor"] += sum(labor.mapped("x_amount"))
        result["product"] += bills
        return dict(result)

    def _compute_x_profit(self):
        for project in self:
            costs = project._swd_cost_breakdown()
            contracts = project.x_contract_ids.filtered(lambda c: c.x_state in ("signed", "closed"))
            to_complete = sum(contracts.mapped("x_estimate_to_complete"))
            project.x_cost_actual = costs["actual"]
            project.x_cost_committed = costs["committed"]
            project.x_cost_to_complete = to_complete
            project.x_cost_final = costs["actual"] + costs["committed"] + to_complete
            project.x_cost_budget = sum(contracts.mapped("x_budget_cost"))
            project.x_profit_projected = project.x_fin_current - project.x_cost_final
            project.x_margin_projected = (
                project.x_profit_projected / project.x_fin_current * 100.0 if project.x_fin_current > 0 else 0.0
            )
            project.x_cash_out = project._swd_cash_out()
            project.x_cash_flow = project.x_fin_received - project.x_cash_out

    def _swd_cash_out(self):
        allocations = self.x_cost_allocation_ids.filtered("x_cash_out")
        labor = self.x_labor_ids.filtered(lambda l: l.x_state == "paid")
        bills = self._swd_vendor_bill_lines().mapped("move_id")
        # Una nota de crédito de proveedor pagada devuelve dinero: resta, no suma.
        paid_bills = sum(
            (-1 if b.move_type == "in_refund" else 1) * (abs(b.amount_total_signed) - abs(b.amount_residual_signed))
            for b in bills
        )
        return sum(allocations.mapped("x_signed_amount")) + sum(labor.mapped("x_amount")) + paid_bills

    def _compute_x_physical_progress(self):
        """Weighted by agreed weights; never a plain average nor the percentage paid."""
        for project in self:
            weighted = project.x_trade_ids.filtered(lambda t: t.x_weight > 0)
            total = sum(weighted.mapped("x_weight"))
            project.x_progress_incomplete = not total or len(weighted) < len(project.x_trade_ids)
            project.x_physical_progress = (
                sum(t.x_weight * t.x_progress for t in weighted) / total if total else 0.0
            )

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def action_swd_create_purchase_orders(self):
        """One PO per manufacturer from approved openings without an order."""
        self.ensure_one()
        openings = self.x_opening_ids.filtered(lambda o: o.x_state == "approved" and not o.x_purchase_line_id)
        if not openings:
            raise UserError(self.env._("No approved openings are waiting to be ordered."))
        missing = openings.filtered(lambda o: not o.x_manufacturer_id)
        if missing:
            raise UserError(self.env._("Set the manufacturer on: %s", ", ".join(missing.mapped("x_code"))))
        orders = self.env["purchase.order"]
        for vendor in openings.mapped("x_manufacturer_id"):
            orders |= self._swd_create_po(vendor, openings.filtered(lambda o: o.x_manufacturer_id == vendor))
        return self._swd_action("purchase.order", self.env._("Purchase Orders"), [("id", "in", orders.ids)])

    def _swd_create_po(self, vendor, openings):
        order = self.env["purchase.order"].create({
            "partner_id": vendor.id,
            "x_project_id": self.id,
            "x_contract_id": openings[:1].x_contract_id.id,
            "order_line": [fields.Command.create(self._swd_po_line_vals(o)) for o in openings],
        })
        for opening, line in zip(openings, order.order_line):
            opening.write({"x_purchase_line_id": line.id, "x_state": "ordered"})
        return order

    def _swd_po_line_vals(self, opening):
        product = opening.x_product_id or self.env.ref("swd_operations.product_swd_opening_unit")
        parts = [opening.x_code, opening.x_location, opening.x_system, opening.x_configuration, opening.x_size_label]
        return {
            "product_id": product.id,
            "name": " · ".join(p for p in parts if p),
            "product_qty": opening.x_quantity,
            "price_unit": opening.x_unit_cost,
        }

    def action_swd_add_opening(self):
        action = self.env["ir.actions.act_window"]._for_xml_id("swd_operations.action_swd_opening_quick")
        action["context"] = {"default_x_project_id": self.id, "default_x_contract_id": self._swd_main_contract().id}
        return action

    def action_swd_add_expense(self):
        """Gasto de este proyecto: el diálogo no pide reparto; se carga completo aquí."""
        action = self.env["ir.actions.act_window"]._for_xml_id("swd_operations.action_swd_cost_entry_quick")
        action["context"] = {"swd_cost_project_id": self.id}
        return action

    def action_swd_vendor_bills(self):
        return self._swd_action(
            "account.move", self.env._("Supplier bills"), [("move_type", "in", ("in_invoice", "in_refund"))],
            {"default_move_type": "in_invoice"},
        )

    def action_swd_labor(self):
        return self._swd_action("swd.labor.line", self.env._("Labor"))

    def action_swd_purchases(self):
        return self._swd_action("purchase.order", self.env._("Purchase Orders"))

    @api.depends("x_client_note_ids")
    def _compute_x_note_count(self):
        # Sin sudo: cada persona cuenta las notas que puede abrir.
        counts = dict(self.env["swd.client.note"]._read_group([("x_project_id", "in", self.ids)], ["x_project_id"], ["__count"]))
        for project in self:
            project.x_note_count = counts.get(project, 0)

    def action_swd_client_notes(self):
        return self._swd_action("swd.client.note", self.env._("Client notes"))

    def action_swd_documents(self):
        action = self._swd_action("ir.attachment", self.env._("Documents"))
        action["domain"] = [("x_swd_project_id", "=", self.id)]
        action["context"] = {"default_x_swd_project_id": self.id, "default_res_model": "project.project", "default_res_id": self.id}
        action["view_mode"] = "list,form"
        action["views"] = [(self.env.ref("swd_operations.ir_attachment_view_list_swd").id, "list"), (False, "form")]
        return action
