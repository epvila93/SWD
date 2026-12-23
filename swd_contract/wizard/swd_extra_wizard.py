from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tools import float_compare


class SwdExtraWizard(models.TransientModel):
    """Trabajo extra que el cliente ya aprobó: un solo diálogo deja el acuerdo y su factura."""

    _name = "swd.extra.wizard"
    _description = "Extra Work"

    x_project_id = fields.Many2one("project.project", string="Project", required=True, domain=[("x_is_swd", "=", True)])
    x_title = fields.Char(string="Extra work", required=True)
    x_line_ids = fields.One2many("swd.extra.wizard.line", "x_wizard_id", string="Lines")
    x_fee_percent = fields.Float(string="Contractor fee %")
    x_fee_amount = fields.Monetary(compute="_compute_x_total", currency_field="x_currency_id", string="Contractor fee")
    x_total = fields.Monetary(compute="_compute_x_total", currency_field="x_currency_id", string="Total")
    x_currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id)
    x_approved_by = fields.Char(string="Approved by", required=True, help="Person who accepted the work for the client.")
    x_channel = fields.Selection(
        [("email", "Email confirmation"), ("paper", "Paper / scanned"), ("verbal", "Verbal / phone")],
        string="How it was approved", default="email", required=True,
    )
    x_evidence = fields.Binary(string="Approval document")
    x_evidence_name = fields.Char(string="File name")
    x_invoice = fields.Boolean(string="Create the invoice now", default=True)

    @api.depends("x_line_ids.x_subtotal", "x_line_ids.x_no_fee", "x_fee_percent")
    def _compute_x_total(self):
        for wizard in self:
            base = sum(wizard.x_line_ids.filtered(lambda l: not l.x_no_fee).mapped("x_subtotal"))
            wizard.x_fee_amount = wizard.x_currency_id.round(base * wizard.x_fee_percent / 100.0) if wizard.x_currency_id else 0.0
            wizard.x_total = sum(wizard.x_line_ids.mapped("x_subtotal")) + wizard.x_fee_amount

    def action_confirm(self):
        self.ensure_one()
        if float_compare(self.x_total, 0.0, precision_digits=2) <= 0:
            raise UserError(self.env._("The total must be positive. To give money back, record a credit on the contract."))
        contract = self.env["swd.contract"].create(self._swd_contract_vals())
        # El cliente ya aprobó por otro medio: no se le pide firmar otra vez.
        contract.with_context(swd_no_email=True).action_send()
        contract._swd_sign({"name": self.x_approved_by, "channel": self.x_channel})
        self._swd_attach_evidence(contract)
        if self.x_invoice and self.env.user.has_group("swd_base.group_swd_accounting"):
            return self._swd_invoice(contract)
        return {"type": "ir.actions.act_window", "res_model": contract._name, "res_id": contract.id, "views": [(False, "form")]}

    def _swd_contract_vals(self):
        return {
            "x_title": self.x_title, "x_project_id": self.x_project_id.id, "x_contract_type": "additional",
            "x_signer_id": self.x_project_id.partner_id.id, "x_fee_percent": self.x_fee_percent,
            "x_line_ids": [Command.create(line._swd_contract_line_vals()) for line in self.x_line_ids],
            "x_milestone_ids": [Command.create({
                "x_name": self.env._("Single payment"), "x_percent": 100.0, "x_trigger_type": "signing",
                "x_trigger_note": self.env._("Due once approved"),
            })],
        }

    def _swd_attach_evidence(self, contract):
        if not self.x_evidence:
            return
        attachment = self.env["ir.attachment"].create({
            "name": self.x_evidence_name or self.env._("Approval"), "datas": self.x_evidence,
            "res_model": contract._name, "res_id": contract.id,
        })
        contract.x_sign_evidence_ids = [Command.link(attachment.id)]

    def _swd_invoice(self, contract):
        """La factura queda en borrador: contabilidad la revisa y la publica."""
        milestone = contract.x_milestone_ids
        wizard = self.env["swd.invoice.wizard"].create({
            "x_project_id": self.x_project_id.id,
            "x_line_ids": [Command.create({
                "x_milestone_id": milestone.id, "x_amount": milestone.x_net_amount, "x_include": True})],
        })
        return wizard.action_create_invoice()


class SwdExtraWizardLine(models.TransientModel):
    _name = "swd.extra.wizard.line"
    _description = "Extra Work Line"

    x_wizard_id = fields.Many2one("swd.extra.wizard", required=True, ondelete="cascade", string="Wizard")
    x_name = fields.Char(string="Description", required=True)
    x_quantity = fields.Float(string="Qty", default=1.0)
    x_price_unit = fields.Monetary(string="Price", currency_field="x_currency_id", help="Write a credit as a negative price.")
    x_no_fee = fields.Boolean(string="No fee", help="Billed at cost: the contractor fee is not applied to this line.")
    x_subtotal = fields.Monetary(compute="_compute_x_subtotal", currency_field="x_currency_id", string="Amount")
    x_currency_id = fields.Many2one(related="x_wizard_id.x_currency_id")

    @api.depends("x_quantity", "x_price_unit")
    def _compute_x_subtotal(self):
        for line in self:
            line.x_subtotal = line.x_quantity * line.x_price_unit

    def _swd_contract_line_vals(self):
        return {
            "x_name": self.x_name, "x_quantity": self.x_quantity, "x_price_unit": self.x_price_unit,
            "x_no_fee": self.x_no_fee, "x_uom": "ls" if self.x_quantity == 1.0 else "ea",
        }
