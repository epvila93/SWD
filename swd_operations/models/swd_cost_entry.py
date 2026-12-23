from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare

COST_CATEGORIES = [
    ("product", "Product (windows, doors, glass, hardware)"),
    ("materials", "Materials & consumables"),
    ("labor", "Own labor & helpers"),
    ("subcontractor", "Subcontractors"),
    ("engineering", "Engineering, permits & inspections"),
    ("transport", "Transport, equipment & tools"),
    ("other", "Other"),
]


class SwdCostEntry(models.Model):
    """Receipts and expenses outside vendor bills. Shared costs split to the cent, never duplicated."""

    _name = "swd.cost.entry"
    _description = "Project Cost Entry"
    _inherit = ["mail.thread"]
    _order = "x_date desc, id desc"
    _rec_name = "x_display"

    x_date = fields.Date(string="Date", required=True, default=fields.Date.context_today)
    x_partner_id = fields.Many2one("res.partner", string="Vendor / person")
    x_reference = fields.Char(string="Document / receipt no.")
    x_description = fields.Char(string="Description", required=True)
    x_category = fields.Selection(COST_CATEGORIES, string="Category", required=True, default="materials")
    x_currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True, string="Currency")
    x_amount = fields.Monetary(string="Amount", required=True, currency_field="x_currency_id")
    x_is_credit = fields.Boolean(string="Credit / return", help="Supplier credit or returned material reduces cost.")
    x_payment_method = fields.Selection(
        [("card", "Card"), ("cash", "Cash"), ("check", "Check"), ("transfer", "Transfer"), ("account", "Supplier account")],
        string="Paid with",
    )
    x_payment_state = fields.Selection(
        [("unpaid", "Unpaid"), ("paid", "Paid"), ("reimbursement_pending", "Reimbursement pending"), ("reimbursed", "Reimbursed")],
        string="Payment status", default="paid", required=True,
    )
    x_paid_by = fields.Selection(
        [("company", "Company"), ("owner", "Owner (personal funds)"), ("employee", "Employee")],
        string="Paid by", default="company", required=True,
        help="Reimbursing the owner does not add cost a second time.",
    )
    x_attachment_ids = fields.Many2many(
        "ir.attachment", "swd_cost_entry_attachment_rel", "cost_id", "attachment_id", string="Receipts"
    )
    x_allocation_ids = fields.One2many("swd.cost.allocation", "x_cost_id", string="Allocation", copy=True)
    x_allocated = fields.Monetary(compute="_compute_x_allocated", store=True, currency_field="x_currency_id", string="Allocated")
    x_company_id = fields.Many2one("res.company", default=lambda self: self.env.company, string="Company")
    x_display = fields.Char(compute="_compute_x_display", string="Display")

    @api.model_create_multi
    def create(self, vals_list):
        """Desde un proyecto, el gasto es entero de ese proyecto salvo que se reparta a mano."""
        project_id = self.env.context.get("swd_cost_project_id")
        for vals in vals_list:
            if project_id and not vals.get("x_allocation_ids"):
                vals["x_allocation_ids"] = [
                    fields.Command.create({"x_project_id": project_id, "x_amount": vals.get("x_amount", 0.0)})
                ]
        return super().create(vals_list)

    @api.depends("x_allocation_ids.x_amount")
    def _compute_x_allocated(self):
        for entry in self:
            entry.x_allocated = sum(entry.x_allocation_ids.mapped("x_amount"))

    def _compute_x_display(self):
        for entry in self:
            entry.x_display = f"{entry.x_date} · {entry.x_description}"

    @api.constrains("x_amount", "x_allocation_ids")
    def _check_x_allocation_sum(self):
        """A $200 receipt split across two projects stays $200."""
        for entry in self:
            if not entry.x_allocation_ids:
                raise ValidationError(self.env._("Allocate the cost to at least one project."))
            if float_compare(entry.x_allocated, entry.x_amount, precision_digits=2):
                raise ValidationError(
                    self.env._(
                        "Allocations add up to %(a).2f but the document is %(t).2f.",
                        a=entry.x_allocated,
                        t=entry.x_amount,
                    )
                )

    def _swd_signed(self, amount):
        return -amount if self.x_is_credit else amount


class SwdCostAllocation(models.Model):
    _name = "swd.cost.allocation"
    _description = "Cost Allocation"

    x_cost_id = fields.Many2one("swd.cost.entry", required=True, ondelete="cascade", index=True, string="Cost")
    x_project_id = fields.Many2one("project.project", string="Project", required=True, index=True,
                                   domain=[("x_is_swd", "=", True)])
    x_contract_id = fields.Many2one("swd.contract", string="Contract", domain="[('x_project_id', '=', x_project_id)]")
    x_amount = fields.Monetary(string="Amount", required=True, currency_field="x_currency_id")
    x_basis = fields.Char(string="Allocation basis", help="Documented criterion for shared costs.")
    x_currency_id = fields.Many2one(related="x_cost_id.x_currency_id")
    x_category = fields.Selection(related="x_cost_id.x_category", store=True)
    x_date = fields.Date(related="x_cost_id.x_date", store=True)

    @api.constrains("x_amount", "x_cost_id")
    def _check_x_parent_sum(self):
        # Editar una asignación suelta no puede inflar el costo del documento.
        self.mapped("x_cost_id")._check_x_allocation_sum()
    x_signed_amount = fields.Monetary(compute="_compute_x_signed_amount", store=True, currency_field="x_currency_id", string="Signed amount")
    x_cash_out = fields.Boolean(compute="_compute_x_signed_amount", store=True, string="Cash out")

    @api.depends("x_amount", "x_cost_id.x_is_credit", "x_cost_id.x_payment_state")
    def _compute_x_signed_amount(self):
        for allocation in self:
            entry = allocation.x_cost_id
            allocation.x_signed_amount = entry._swd_signed(allocation.x_amount)
            allocation.x_cash_out = entry.x_payment_state in ("paid", "reimbursed", "reimbursement_pending")
