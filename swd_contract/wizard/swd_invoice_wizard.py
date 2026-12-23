from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

from ..models.swd_milestone import add_business_days


class SwdInvoiceWizard(models.TransientModel):
    _name = "swd.invoice.wizard"
    _description = "Invoice Eligible Milestones"

    x_project_id = fields.Many2one("project.project", string="Project", required=True)
    x_show_all = fields.Boolean(string="Include non-eligible (exception)")
    x_exception_reason = fields.Char(string="Exception reason")
    x_invoice_date = fields.Date(string="Invoice date", default=fields.Date.context_today, required=True)
    x_due_days = fields.Integer(string="Due in (business days)", default=3)
    x_show_contract_balance = fields.Boolean(string="Show contract balance on document", default=True)
    x_line_ids = fields.One2many("swd.invoice.wizard.line", "x_wizard_id", string="Milestones")
    x_total = fields.Monetary(compute="_compute_x_total", currency_field="x_currency_id", string="Total to bill")
    x_currency_id = fields.Many2one(related="x_project_id.x_currency_id")

    @api.depends("x_line_ids.x_amount", "x_line_ids.x_include")
    def _compute_x_total(self):
        for wizard in self:
            wizard.x_total = sum(wizard.x_line_ids.filtered("x_include").mapped("x_amount"))

    @api.onchange("x_project_id", "x_show_all")
    def _onchange_load_lines(self):
        self.x_line_ids = [fields.Command.clear()] + [
            fields.Command.create(vals) for vals in self._swd_line_vals()
        ]

    def _swd_line_vals(self):
        domain = [("x_project_id", "=", self.x_project_id.id), ("x_is_active", "=", True)]
        milestones = self.env["swd.milestone"].search(domain).filtered(
            lambda m: m.x_to_invoice_amount > 0 and (self.x_show_all or m._swd_is_billable())
        )
        return [
            {
                "x_milestone_id": m.id,
                "x_amount": m._swd_available_to_invoice(),
                "x_include": False,
            }
            for m in milestones
        ]

    def action_create_invoice(self):
        self.ensure_one()
        lines = self.x_line_ids.filtered("x_include")
        if not lines:
            raise UserError(self.env._("Select at least one milestone."))
        lines._swd_validate(self)
        move = self.env["account.move"].create(self._swd_move_vals(lines))
        self._swd_log_exceptions(lines, move)
        return {"type": "ir.actions.act_window", "res_model": "account.move", "res_id": move.id, "view_mode": "form"}

    def _swd_move_vals(self, lines):
        return {
            "move_type": "out_invoice",
            "partner_id": self.x_project_id.partner_id.id,
            "x_project_id": self.x_project_id.id,
            "invoice_date": self.x_invoice_date,
            "invoice_date_due": add_business_days(self.x_invoice_date, self.x_due_days),
            "x_swd_show_contract_balance": self.x_show_contract_balance,
            "invoice_line_ids": [fields.Command.create(vals) for line in lines for vals in line._swd_invoice_line_vals()],
        }

    def _swd_log_exceptions(self, lines, move):
        forced = lines.filtered(lambda l: not l.x_milestone_id._swd_is_billable())
        if forced:
            names = ", ".join(forced.mapped("x_milestone_id.display_name"))
            move.message_post(body=self.env._("Billed by exception (%(r)s): %(n)s", r=self.x_exception_reason, n=names))


class SwdInvoiceWizardLine(models.TransientModel):
    _name = "swd.invoice.wizard.line"
    _description = "Invoice Wizard Line"

    x_wizard_id = fields.Many2one("swd.invoice.wizard", required=True, ondelete="cascade", string="Wizard")
    x_include = fields.Boolean(string="Bill")
    x_milestone_id = fields.Many2one("swd.milestone", string="Milestone", required=True, readonly=True)
    x_agreement = fields.Char(related="x_milestone_id.x_agreement_label")
    x_state = fields.Selection(related="x_milestone_id.x_state")
    x_trigger_note = fields.Char(related="x_milestone_id.x_trigger_note")
    x_net_amount = fields.Monetary(related="x_milestone_id.x_net_amount", currency_field="x_currency_id")
    x_invoiced_amount = fields.Monetary(related="x_milestone_id.x_invoiced_amount", currency_field="x_currency_id")
    x_amount = fields.Monetary(string="Amount to bill", currency_field="x_currency_id")
    x_currency_id = fields.Many2one(related="x_milestone_id.x_currency_id")

    def _swd_invoice_line_vals(self):
        """Una línea por hito, salvo un acuerdo que se cobra completo: ahí se detalla lo mismo que se aprobó."""
        rows = self._swd_breakdown() or [(self.x_milestone_id.display_name, 1.0, self.x_amount)]
        return [
            {
                "product_id": self.env.ref("swd_contract.product_swd_milestone").id,
                "name": name, "quantity": quantity, "price_unit": price,
                "tax_ids": [fields.Command.clear()], "x_milestone_id": self.x_milestone_id.id,
            }
            for name, quantity, price in rows
        ]

    def _swd_breakdown(self):
        """Detalle (texto, cantidad, precio) si el hito cubre todo el acuerdo y nada se facturó ni acreditó."""
        milestone = self.x_milestone_id
        source = milestone.x_change_order_id or milestone.x_contract_id
        rows = source._swd_priced_rows()
        total = sum(round(quantity * price, 2) for _name, quantity, price in rows)
        whole = len(source.x_milestone_ids) == 1 and not milestone.x_adjustment_amount and not milestone.x_invoiced_amount
        if whole and not float_compare(total, self.x_amount, precision_digits=2):
            return rows
        return []

    def _swd_validate(self, wizard):
        """Reject amounts above what is left to bill and non-eligible milestones without authorization."""
        authorized = self.env.user.has_group("swd_base.group_swd_manager") and wizard.x_exception_reason
        for line in self:
            line._swd_validate_amount()
            if not line.x_milestone_id._swd_is_billable():
                if not authorized:
                    raise UserError(self.env._(
                        "%s is not eligible. A manager must authorize the exception with a reason.",
                        line.x_milestone_id.display_name,
                    ))
                # La excepción queda registrada en el hito, con su motivo y quién la autorizó.
                line.x_milestone_id._swd_grant_exception(wizard.x_exception_reason)

    def _swd_validate_amount(self):
        milestone = self.x_milestone_id
        if float_compare(self.x_amount, 0.0, precision_digits=2) <= 0:
            raise UserError(self.env._("%s: the amount must be positive.", milestone.display_name))
        available = milestone._swd_available_to_invoice()
        if float_compare(self.x_amount, available, precision_digits=2) > 0:
            raise UserError(self.env._("%(m)s: only %(a).2f is left to invoice (drafts included).",
                                       m=milestone.display_name, a=available))


class SwdMilestoneBilling(models.Model):
    _inherit = "swd.milestone"

    def _swd_available_to_invoice(self):
        """Drafts reserve their amount so two drafts never bill the same milestone."""
        self.ensure_one()
        drafts = self.x_invoice_line_ids.filtered(
            lambda l: l.parent_state == "draft" and l.move_id.move_type == "out_invoice"
        )
        return max(self.x_net_amount - self.x_invoiced_amount - sum(drafts.mapped("price_total")), 0.0)
