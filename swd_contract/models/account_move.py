from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class AccountMove(models.Model):
    _inherit = "account.move"

    x_project_id = fields.Many2one(
        "project.project", string="Project", index=True, domain=[("x_is_swd", "=", True)]
    )
    x_swd_show_contract_balance = fields.Boolean(
        string="Show contract balance on document",
        help="When unchecked the payment request shows only this invoice's amount.",
    )
    x_swd_is_payment_request = fields.Boolean(
        compute="_compute_x_swd_is_payment_request", string="Milestone invoice"
    )

    @api.depends("invoice_line_ids.x_milestone_id")
    def _compute_x_swd_is_payment_request(self):
        for move in self:
            move.x_swd_is_payment_request = bool(move.invoice_line_ids.filtered("x_milestone_id"))

    def _compute_payment_count(self):
        """Compras lee facturas de proveedor pero no pagos; sin esto no puede abrir el formulario."""
        if self.env["account.payment"].has_access("read"):
            return super()._compute_payment_count()
        self.payment_count = 0

    def _compute_origin_so_count(self):
        if self.env["sale.order.line"].has_access("read"):
            return super()._compute_origin_so_count()
        self.sale_order_count = 0

    def _post(self, soft=True):
        self._swd_check_milestone_billing()
        posted = super()._post(soft=soft)
        advances = posted.sudo().invoice_line_ids.x_milestone_id.x_allocation_ids
        advances.x_payment_id._swd_match_invoices()
        return posted

    def action_invoice_sent(self):
        """La factura de una obra sale con nuestro correo y nuestro PDF, no con los genéricos."""
        if len(self) != 1 or not self.x_project_id or self.move_type != "out_invoice":
            return super().action_invoice_sent()
        lang = self.x_project_id.partner_id.lang
        name = self.with_context(lang=lang).env._("Invoice %s.pdf", (self.name or "").replace("/", "-"))
        project = self.x_project_id
        attachment = project._swd_pdf_attachment("swd_contract.report_swd_payment_request", self, name)
        action = project._swd_compose_action(self, self.env.ref("swd_contract.mail_template_invoice"), attachment)
        action["context"]["swd_invoice_sent"] = True
        return action

    def _swd_check_milestone_billing(self):
        """A milestone is never invoiced twice; partial billing must stay within its amount."""
        lines = self.filtered(lambda m: m.move_type == "out_invoice").invoice_line_ids.filtered("x_milestone_id")
        for milestone in lines.mapped("x_milestone_id"):
            new_amount = sum(lines.filtered(lambda l: l.x_milestone_id == milestone).mapped("price_subtotal"))
            if not milestone.x_is_active and not milestone.x_exception_eligible:
                raise UserError(
                    self.env._("%s belongs to an agreement that is not signed/approved.", milestone.display_name)
                )
            if not milestone._swd_is_billable() and not milestone.x_exception_eligible:
                raise UserError(
                    self.env._(
                        "%s is not ready to bill (condition not met or blocked). "
                        "A manager must authorize the exception with a reason.",
                        milestone.display_name,
                    )
                )
            limit = milestone.x_net_amount - milestone.x_invoiced_amount
            if float_compare(new_amount, limit, precision_digits=2) > 0:
                raise UserError(
                    self.env._(
                        "%(m)s: invoicing %(new).2f exceeds the %(left).2f left to invoice. "
                        "Use a credit note to correct a posted invoice.",
                        m=milestone.display_name,
                        new=new_amount,
                        left=limit,
                    )
                )
            if milestone.x_project_id and self.filtered(lambda m: m.x_project_id != milestone.x_project_id):
                raise UserError(self.env._("All milestone lines of an invoice must belong to its project."))

    def _swd_contract_balance_rows(self):
        """Rows for the payment request: per agreement value, previously paid and balance."""
        self.ensure_one()
        sources = self.invoice_line_ids.mapped("x_milestone_id").mapped(
            lambda m: m.x_change_order_id or m.x_contract_id
        )
        return [source._swd_agreement_row() for source in sources]


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    x_milestone_id = fields.Many2one("swd.milestone", string="Milestone", index=True, copy=True)
    x_contract_id = fields.Many2one(related="x_milestone_id.x_contract_id", store=True, string="Contract")
    x_change_order_id = fields.Many2one(
        related="x_milestone_id.x_change_order_id", store=True, string="Change order"
    )
    x_project_id = fields.Many2one(
        "project.project", string="Project", index=True,
        compute="_compute_x_project_id", store=True, readonly=False,
    )

    @api.depends("x_milestone_id", "move_id.x_project_id")
    def _compute_x_project_id(self):
        for line in self:
            line.x_project_id = line.x_milestone_id.x_project_id or line.move_id.x_project_id
