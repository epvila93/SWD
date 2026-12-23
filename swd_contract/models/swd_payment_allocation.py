from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare


class SwdPaymentAllocation(models.Model):
    """An allocation distributes money already received; it is never new income."""

    _name = "swd.payment.allocation"
    _description = "Payment Allocation"
    _inherit = ["mail.thread"]
    _order = "x_date desc, id desc"
    _rec_name = "x_display"

    x_payment_id = fields.Many2one(
        "account.payment", string="Payment", required=True, index=True, ondelete="restrict"
    )
    x_date = fields.Date(related="x_payment_id.date", store=True, string="Date")
    x_partner_id = fields.Many2one(related="x_payment_id.partner_id", store=True, string="Client")
    x_currency_id = fields.Many2one(related="x_payment_id.currency_id")
    x_milestone_id = fields.Many2one("swd.milestone", string="Milestone", index=True)
    x_contract_id = fields.Many2one(
        "swd.contract", string="Contract", index=True,
        compute="_compute_x_contract_id", store=True, readonly=False,
    )
    x_change_order_id = fields.Many2one(related="x_milestone_id.x_change_order_id", store=True)
    x_project_id = fields.Many2one(
        "project.project", string="Project", index=True,
        compute="_compute_x_project_id", store=True, readonly=False,
    )
    x_invoice_id = fields.Many2one(
        "account.move", string="Invoice", domain=[("move_type", "=", "out_invoice")],
        help="Empty for advances received before the invoice exists.",
    )
    x_amount = fields.Monetary(string="Amount", required=True, currency_field="x_currency_id", tracking=True)
    x_state = fields.Selection(
        [("active", "Active"), ("reversed", "Reversed")], default="active", required=True, tracking=True,
        string="Status",
    )
    x_counts = fields.Boolean(compute="_compute_x_counts", store=True, string="Counts")
    x_is_advance = fields.Boolean(compute="_compute_x_is_advance", string="Advance")
    x_reversal_reason = fields.Char(string="Reversal reason", readonly=True)
    x_reversed_by_id = fields.Many2one("res.users", string="Reversed by", readonly=True)
    x_reversed_date = fields.Datetime(string="Reversed on", readonly=True)
    x_note = fields.Char(string="Concept", help="Shown on the client receipt.")
    x_display = fields.Char(compute="_compute_x_display", string="Display")

    @api.depends("x_milestone_id")
    def _compute_x_contract_id(self):
        for allocation in self:
            if allocation.x_milestone_id:
                allocation.x_contract_id = allocation.x_milestone_id.x_contract_id

    @api.depends("x_milestone_id", "x_contract_id", "x_payment_id.x_project_id")
    def _compute_x_project_id(self):
        for allocation in self:
            allocation.x_project_id = (
                allocation.x_milestone_id.x_project_id
                or allocation.x_contract_id.x_project_id
                or allocation.x_payment_id.x_project_id
            )

    @api.depends("x_state", "x_payment_id.x_counts")
    def _compute_x_counts(self):
        for allocation in self:
            allocation.x_counts = allocation.x_state == "active" and allocation.x_payment_id.x_counts

    @api.depends("x_invoice_id")
    def _compute_x_is_advance(self):
        for allocation in self:
            allocation.x_is_advance = not allocation.x_invoice_id

    def _compute_x_display(self):
        for allocation in self:
            target = allocation.x_milestone_id.display_name or allocation.x_contract_id.display_name or ""
            allocation.x_display = f"{allocation.x_payment_id.name or ''} → {target}"

    @api.model_create_multi
    def create(self, vals_list):
        allocations = super().create(vals_list)
        allocations.x_payment_id._swd_match_invoices()
        return allocations

    def _swd_invoice(self):
        """La factura indicada o, si fue un adelanto, la que después se emitió por ese hito."""
        self.ensure_one()
        return self.x_invoice_id or self.x_milestone_id.sudo().x_invoice_line_ids.filtered(
            lambda l: l.parent_state == "posted" and l.move_id.move_type == "out_invoice"
            and l.move_id.payment_state in ("not_paid", "partial")
        )[:1].move_id

    # ------------------------------------------------------------------
    # Integrity
    # ------------------------------------------------------------------
    @api.constrains("x_amount", "x_milestone_id", "x_contract_id", "x_project_id", "x_state")
    def _check_x_integrity(self):
        for allocation in self:
            if float_compare(allocation.x_amount, 0.0, precision_digits=2) <= 0:
                raise ValidationError(self.env._("Allocation amounts must be positive; use a reversal instead."))
            if not (allocation.x_milestone_id or allocation.x_contract_id):
                raise ValidationError(self.env._("An allocation targets a milestone or a contract."))
            allocation._swd_check_client()
            allocation._swd_check_target_active()
            allocation._swd_check_payment_cap()
            allocation._swd_check_milestone_cap()

    def _swd_check_target_active(self):
        """El dinero se aplica a acuerdos firmados: aplicado a uno cancelado dejaría saldos negativos."""
        if self.x_state != "active":
            return
        milestone = self.x_milestone_id
        if milestone and not milestone.x_is_active:
            raise ValidationError(
                self.env._("%s belongs to an agreement that is not signed or approved.", milestone.display_name)
            )
        if not milestone and self.x_contract_id.x_state not in ("signed", "closed"):
            raise ValidationError(self.env._("Money is applied only to signed contracts."))

    def _swd_check_payment_cap(self):
        payment = self.x_payment_id
        applied = sum(payment.x_allocation_ids.filtered(lambda a: a.x_state == "active").mapped("x_amount"))
        if float_compare(applied, payment.amount, precision_digits=2) > 0:
            raise ValidationError(
                self.env._(
                    "Cannot apply %(a).2f: payment %(p)s only received %(r).2f.",
                    a=applied,
                    p=payment.display_name,
                    r=payment.amount,
                )
            )

    def _swd_check_client(self):
        project = self.x_project_id
        payer = self.x_payment_id.partner_id.commercial_partner_id
        if project and payer and project.partner_id.commercial_partner_id != payer:
            raise ValidationError(
                self.env._("The payment client does not match the project client.")
            )

    def _swd_check_milestone_cap(self):
        milestone = self.x_milestone_id
        if not milestone or self.env.context.get("swd_allow_credit_balance"):
            return
        applied = sum(milestone.x_allocation_ids.filtered(lambda a: a.x_state == "active").mapped("x_amount"))
        if float_compare(applied, milestone.x_net_amount, precision_digits=2) > 0:
            raise ValidationError(
                self.env._(
                    "%(m)s would receive %(a).2f but its amount is %(n).2f. Leave the rest unapplied.",
                    m=milestone.display_name,
                    a=applied,
                    n=milestone.x_net_amount,
                )
            )

    @api.ondelete(at_uninstall=False)
    def _unlink_never_counted(self):
        if any(a.x_state == "reversed" for a in self):
            # Una reversión es la pista de auditoría del dinero devuelto.
            raise UserError(self.env._("Reversed allocations are kept as the audit trail."))
        if any(a.x_state == "active" and a.x_payment_id.state in ("in_process", "paid") for a in self):
            raise UserError(self.env._("Applied money is reversed with a reason, never deleted."))

    def _swd_reverse(self, reason):
        if not reason:
            raise UserError(self.env._("A reversal needs a reason."))
        active = self.filtered(lambda a: a.x_state == "active")
        active.x_payment_id._swd_unmatch_invoices(active.x_invoice_id | active.x_milestone_id.x_invoice_line_ids.move_id)
        active.write(
            {
                "x_state": "reversed",
                "x_reversal_reason": reason,
                "x_reversed_by_id": self.env.uid,
                "x_reversed_date": fields.Datetime.now(),
            }
        )
        active.x_payment_id._swd_match_invoices()

    def action_reverse(self):
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Reverse allocation"),
            "res_model": "swd.reason.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_x_action": "allocation_reverse",
                "default_x_res_model": self._name,
                "default_x_res_ids": ",".join(str(i) for i in self.ids),
            },
        }

    def _swd_concept(self):
        """Client-facing description of what the money covered."""
        self.ensure_one()
        if self.x_note:
            return self.x_note
        milestone = self.x_milestone_id
        if milestone:
            source = milestone.x_change_order_id or milestone.x_contract_id
            return f"{source.x_title} — {milestone.x_name}"
        return self.x_contract_id.x_title
