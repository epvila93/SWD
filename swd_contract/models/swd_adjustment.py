from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

# Campos que deciden cuánto baja o sube el contrato: solo el flujo de aprobación los cambia.
DECISION_FIELDS = {"x_state", "x_amount", "x_milestone_id", "x_contract_id", "x_kind"}


class SwdAdjustment(models.Model):
    """Credits and price revisions keep original, adjustment and net visible exactly once."""

    _name = "swd.adjustment"
    _description = "Contract Credit / Adjustment"
    _inherit = ["mail.thread"]
    _order = "x_date desc, id desc"
    _rec_name = "x_name"

    x_name = fields.Char(string="Reason", required=True, translate=True)
    x_contract_id = fields.Many2one("swd.contract", string="Contract", required=True, index=True, ondelete="cascade")
    x_project_id = fields.Many2one(related="x_contract_id.x_project_id", store=True)
    x_milestone_id = fields.Many2one(
        "swd.milestone", string="Applied to milestone",
        domain="[('x_contract_id', '=', x_contract_id), ('x_change_order_id', '=', False)]",
        help="The milestone whose amount this credit reduces.",
    )
    x_kind = fields.Selection(
        [("credit", "Material / price credit"), ("discount", "Discount"), ("revision", "Price revision")],
        string="Kind",
        default="credit",
        required=True,
    )
    x_amount = fields.Monetary(
        string="Adjustment", currency_field="x_currency_id", required=True,
        help="Negative for credits; positive for an approved incremental revision.",
    )
    x_currency_id = fields.Many2one(related="x_contract_id.x_currency_id")
    x_date = fields.Date(string="Date", default=fields.Date.context_today)
    x_state = fields.Selection(
        [("draft", "Draft"), ("approved", "Approved"), ("cancelled", "Cancelled")],
        string="Status",
        default="draft",
        tracking=True,
    )
    x_approved_by_id = fields.Many2one("res.users", string="Approved by", readonly=True)
    x_approved_date = fields.Date(string="Approved on", readonly=True)
    x_original_amount = fields.Monetary(related="x_contract_id.x_signed_amount", string="Original contract")
    x_portal_visible = fields.Boolean(string="Visible on portal", default=True)

    @api.constrains("x_kind", "x_amount")
    def _check_x_amount_sign(self):
        for adjustment in self:
            if adjustment.x_kind in ("credit", "discount") and adjustment.x_amount >= 0:
                raise ValidationError(self.env._("A credit or discount must be a negative amount."))
            if not adjustment.x_amount:
                raise ValidationError(self.env._("The adjustment amount cannot be zero."))

    def write(self, vals):
        if DECISION_FIELDS & set(vals) and not self.env.context.get("swd_force_write"):
            if "x_state" in vals:
                raise UserError(self.env._("Credits are approved or cancelled only with their buttons."))
            if any(a.x_state != "draft" for a in self):
                raise UserError(self.env._("Approved or cancelled credits are frozen; create a new one."))
        return super().write(vals)

    def _swd_require_manager(self):
        if not self.env.user.has_group("swd_base.group_swd_manager"):
            raise UserError(self.env._("Only an owner/manager approves or cancels credits."))

    def action_approve(self):
        self._swd_require_manager()
        for adjustment in self.filtered(lambda a: a.x_state == "draft"):
            if adjustment.x_contract_id.x_state not in ("signed", "closed"):
                raise UserError(self.env._("Credits apply to signed contracts only."))
            if not adjustment.x_milestone_id:
                # Sin hito, el valor del contrato baja pero el calendario no: se facturaría de más.
                raise UserError(self.env._("Choose the milestone this credit reduces before approving it."))
            adjustment.with_context(swd_force_write=True).write(
                {
                    "x_state": "approved",
                    "x_approved_by_id": self.env.uid,
                    "x_approved_date": fields.Date.context_today(self),
                }
            )

    def action_cancel(self):
        if any(a.x_state == "approved" for a in self):
            self._swd_require_manager()
        for adjustment in self:
            milestone = adjustment.x_milestone_id
            if adjustment.x_state == "approved" and milestone and milestone.x_invoiced_amount:
                raise UserError(
                    self.env._("The credited milestone is already invoiced; issue a credit note instead.")
                )
        self.with_context(swd_force_write=True).write({"x_state": "cancelled"})

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        if any(a.x_state == "approved" for a in self):
            raise UserError(self.env._("Approved credits are cancelled, never deleted."))
