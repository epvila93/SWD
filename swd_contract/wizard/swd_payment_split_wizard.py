from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

METHODS = [("wire", "Wire"), ("ach", "ACH"), ("check", "Check"), ("zelle", "Zelle"), ("card", "Card"),
           ("cash", "Cash"), ("financing", "Financing"), ("other", "Other")]


class SwdPaymentSplitWizard(models.TransientModel):
    """Record one real bank movement once and split it across agreements (office console flow)."""

    _name = "swd.payment.split.wizard"
    _description = "Record and split a client payment"

    x_project_id = fields.Many2one("project.project", string="Project", required=True,
                                   domain=[("x_is_swd", "=", True)])
    x_date = fields.Date(string="Date", required=True, default=fields.Date.context_today)
    x_method = fields.Selection(METHODS, string="Method", required=True, default="wire")
    x_reference = fields.Char(string="Bank reference")
    x_amount = fields.Monetary(string="Amount received", required=True, currency_field="x_currency_id")
    x_cash_state = fields.Selection(
        [("pending", "Pending verification"), ("confirmed", "Confirmed")], default="confirmed", required=True,
        string="Cash status",
    )
    x_currency_id = fields.Many2one(related="x_project_id.x_currency_id")
    x_line_ids = fields.One2many("swd.payment.split.wizard.line", "x_wizard_id", string="Split")
    x_allocated = fields.Monetary(compute="_compute_x_allocated", currency_field="x_currency_id", string="Applied")
    x_unapplied = fields.Monetary(compute="_compute_x_allocated", currency_field="x_currency_id", string="Unapplied")

    @api.depends("x_amount", "x_line_ids.x_amount")
    def _compute_x_allocated(self):
        for wizard in self:
            wizard.x_allocated = sum(wizard.x_line_ids.mapped("x_amount"))
            wizard.x_unapplied = wizard.x_amount - wizard.x_allocated

    @api.onchange("x_project_id")
    def _onchange_x_project_id(self):
        milestones = self.x_project_id.x_milestone_ids.filtered(lambda m: m.x_is_active and m.x_remaining_amount > 0.005)
        self.x_line_ids = [Command.clear()] + [Command.create({"x_milestone_id": m.id}) for m in milestones]

    @api.onchange("x_line_ids")
    def _onchange_x_line_ids(self):
        """Va en el diálogo y no en la línea: el navegador solo avisa del cambio al diálogo."""
        for line in self.x_line_ids.filtered(lambda l: l.x_full != l.x_full_applied):
            line.x_amount = line.x_remaining if line.x_full else 0.0
            line.x_full_applied = line.x_full

    def action_confirm(self):
        """Create one payment and its allocations; the rest stays unapplied until instructed."""
        self.ensure_one()
        self._validate_split()
        payment = self._create_payment()
        for line in self.x_line_ids.filtered(lambda l: l.x_amount > 0):
            self.env["swd.payment.allocation"].create({
                "x_payment_id": payment.id, "x_milestone_id": line.x_milestone_id.id, "x_amount": line.x_amount,
                "x_invoice_id": line._swd_open_invoice().id,
            })
        return {"type": "ir.actions.act_window", "res_model": "account.payment", "res_id": payment.id, "view_mode": "form"}

    def _validate_split(self):
        if float_compare(self.x_amount, 0.0, precision_digits=2) <= 0:
            raise UserError(self.env._("Enter the amount received."))
        if float_compare(self.x_allocated, self.x_amount, precision_digits=2) > 0:
            raise UserError(self.env._("The split (%(a).2f) exceeds the amount received (%(r).2f).",
                                       a=self.x_allocated, r=self.x_amount))
        for line in self.x_line_ids.filtered(lambda l: l.x_amount > 0):
            if float_compare(line.x_amount, line.x_remaining, precision_digits=2) > 0:
                raise UserError(self.env._("%s receives more than its balance.", line.x_milestone_id.display_name))

    def _create_payment(self):
        payment = self.env["account.payment"].create({
            "payment_type": "inbound", "partner_type": "customer", "partner_id": self.x_project_id.partner_id.id,
            "amount": self.x_amount, "date": self.x_date, "memo": self.x_reference, "x_project_id": self.x_project_id.id,
            "x_swd_method": self.x_method, "x_cash_state": self.x_cash_state,
        })
        payment.action_post()
        return payment


class SwdPaymentSplitWizardLine(models.TransientModel):
    _name = "swd.payment.split.wizard.line"
    _description = "Payment split line"

    x_wizard_id = fields.Many2one("swd.payment.split.wizard", required=True, ondelete="cascade", string="Wizard")
    x_milestone_id = fields.Many2one("swd.milestone", string="Milestone", required=True, readonly=True)
    x_agreement = fields.Char(related="x_milestone_id.x_agreement_label", string="Agreement")
    x_remaining = fields.Monetary(related="x_milestone_id.x_remaining_amount", currency_field="x_currency_id",
                                  string="Balance")
    x_full = fields.Boolean(string="Full balance")
    x_full_applied = fields.Boolean(string="Full balance applied")
    x_amount = fields.Monetary(string="Apply", currency_field="x_currency_id")
    x_currency_id = fields.Many2one(related="x_milestone_id.x_currency_id")

    def _swd_open_invoice(self):
        lines = self.x_milestone_id.x_invoice_line_ids.filtered(
            lambda l: l.parent_state == "posted" and l.move_id.payment_state in ("not_paid", "partial")
        )
        return lines[:1].move_id
