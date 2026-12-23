from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

TRIGGER_TYPES = [
    ("signing", "Contract signing"),
    ("date", "Calendar date"),
    ("permit", "Permit issuance"),
    ("delivery", "Material delivery"),
    ("installation_start", "Installation start"),
    ("progress", "Work progress"),
    ("inspection", "Inspection approval"),
    ("punch_list", "Punch list completion"),
    ("completion", "Completion"),
    ("custom", "Other event"),
]
MILESTONE_STATES = [
    ("planned", "Planned"),
    ("blocked", "Blocked"),
    ("eligible", "Eligible to invoice"),
    ("partially_invoiced", "Partially invoiced"),
    ("invoiced", "Invoiced"),
    ("partially_paid", "Partially paid"),
    ("paid", "Paid"),
]
SCHEDULE_FIELDS = {"x_amount_type", "x_percent", "x_fixed_amount", "x_amount"}
# Lo que el cliente vio en el calendario enviado: importe, condición de cobro, plazo y documento.
FROZEN_FIELDS = SCHEDULE_FIELDS | {
    "x_trigger_type", "x_due_days", "x_due_business_days", "x_contract_id", "x_change_order_id",
}
# La excepción de cobro solo la concede un gerente por _swd_grant_exception.
EXCEPTION_FIELDS = {"x_exception_eligible", "x_exception_reason", "x_exception_user_id"}
# Estados en los que el documento de origen todavía se puede editar.
CONTRACT_EDITABLE = ("draft", "negotiation")
ORDER_EDITABLE = ("draft", "revision_requested")


def add_business_days(start, days):
    """Suma días de lunes a viernes; los feriados se manejan a mano."""
    current = start
    while days > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days -= 1
    return current


class SwdMilestone(models.Model):
    _name = "swd.milestone"
    _description = "Payment Milestone"
    _inherit = ["mail.thread"]
    _order = "x_project_id, x_contract_id, x_change_order_id, x_sequence, id"
    _rec_name = "x_name"

    x_sequence = fields.Integer(default=10, string="Sequence")
    x_name = fields.Char(string="Milestone", required=True, translate=True)
    x_contract_id = fields.Many2one("swd.contract", string="Contract", index=True, ondelete="cascade")
    x_change_order_id = fields.Many2one("swd.change.order", string="Change order", index=True, ondelete="cascade")
    x_project_id = fields.Many2one(
        "project.project", string="Project", compute="_compute_x_project_id", store=True, index=True
    )
    x_partner_id = fields.Many2one(related="x_project_id.partner_id", string="Client", store=True)
    x_currency_id = fields.Many2one(
        "res.currency", compute="_compute_x_project_id", store=True, string="Currency"
    )
    x_amount_type = fields.Selection(
        [("percent", "Percentage"), ("fixed", "Fixed amount")], default="percent", required=True, string="Basis"
    )
    x_percent = fields.Float(string="%")
    x_fixed_amount = fields.Monetary(string="Fixed amount", currency_field="x_currency_id")
    x_amount = fields.Monetary(string="Scheduled", currency_field="x_currency_id", tracking=True)
    x_adjustment_ids = fields.One2many("swd.adjustment", "x_milestone_id", string="Credits")
    x_adjustment_amount = fields.Monetary(
        string="Credit amount", compute="_compute_x_net_amount", store=True, currency_field="x_currency_id"
    )
    x_net_amount = fields.Monetary(
        string="Amount", compute="_compute_x_net_amount", store=True, currency_field="x_currency_id"
    )
    x_trigger_type = fields.Selection(TRIGGER_TYPES, string="Trigger", default="custom", required=True)
    x_trigger_note = fields.Char(string="Release condition", translate=True)
    x_planned_date = fields.Date(string="Planned date")
    x_condition_met = fields.Boolean(string="Condition met", tracking=True, copy=False)
    x_condition_date = fields.Date(string="Condition met on", tracking=True, copy=False)
    x_evidence_ids = fields.Many2many(
        "ir.attachment", "swd_milestone_evidence_rel", "milestone_id", "attachment_id", string="Evidence"
    )
    x_due_days = fields.Integer(string="Due days after condition")
    x_due_business_days = fields.Boolean(string="Business days")
    x_due_date = fields.Date(string="Due date", compute="_compute_x_due_date", store=True)
    x_manual_block = fields.Boolean(string="Blocked", tracking=True)
    x_block_reason = fields.Char(string="Block reason")
    x_exception_eligible = fields.Boolean(string="Authorized exception", readonly=True, copy=False, tracking=True)
    x_exception_reason = fields.Char(string="Exception reason", readonly=True, copy=False)
    x_exception_user_id = fields.Many2one("res.users", string="Authorized by", readonly=True, copy=False)
    x_is_active = fields.Boolean(
        string="Active obligation", compute="_compute_x_is_active", store=True,
        help="Only milestones of signed contracts or approved change orders are obligations.",
    )
    x_invoice_line_ids = fields.One2many("account.move.line", "x_milestone_id", string="Invoice lines")
    x_allocation_ids = fields.One2many("swd.payment.allocation", "x_milestone_id", string="Payment allocations")
    x_invoiced_amount = fields.Monetary(
        string="Invoiced", compute="_compute_x_invoiced_amount", store=True, currency_field="x_currency_id"
    )
    x_paid_amount = fields.Monetary(
        string="Paid", compute="_compute_x_paid_amount", store=True, currency_field="x_currency_id"
    )
    x_to_invoice_amount = fields.Monetary(
        string="To invoice", compute="_compute_x_balances", store=True, currency_field="x_currency_id"
    )
    x_remaining_amount = fields.Monetary(
        string="Remaining", compute="_compute_x_balances", store=True, currency_field="x_currency_id"
    )
    x_state = fields.Selection(
        MILESTONE_STATES, string="Status", compute="_compute_x_state", store=True, tracking=True
    )
    x_agreement_label = fields.Char(compute="_compute_x_agreement_label", string="Agreement")

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------
    @api.depends("x_contract_id.x_project_id", "x_change_order_id.x_project_id", "x_contract_id.x_currency_id")
    def _compute_x_project_id(self):
        for milestone in self:
            source = milestone.x_change_order_id or milestone.x_contract_id
            milestone.x_project_id = source.x_project_id
            milestone.x_currency_id = (
                milestone.x_contract_id.x_currency_id or self.env.company.currency_id
            )

    @api.depends("x_contract_id.x_state", "x_change_order_id.x_state")
    def _compute_x_is_active(self):
        for milestone in self:
            if milestone.x_change_order_id:
                milestone.x_is_active = milestone.x_change_order_id.x_state == "approved"
            else:
                milestone.x_is_active = milestone.x_contract_id.x_state in ("signed", "closed")

    @api.depends("x_amount", "x_adjustment_ids.x_amount", "x_adjustment_ids.x_state")
    def _compute_x_net_amount(self):
        for milestone in self:
            approved = milestone.x_adjustment_ids.filtered(lambda a: a.x_state == "approved")
            milestone.x_adjustment_amount = sum(approved.mapped("x_amount"))
            milestone.x_net_amount = milestone.x_amount + milestone.x_adjustment_amount

    @api.depends("x_condition_date", "x_due_days", "x_due_business_days", "x_planned_date", "x_trigger_type")
    def _compute_x_due_date(self):
        for milestone in self:
            if milestone.x_trigger_type == "date" and milestone.x_planned_date:
                start = milestone.x_planned_date
            else:
                start = milestone.x_condition_date
            milestone.x_due_date = milestone._swd_add_days(start) if start else False

    def _swd_add_days(self, start):
        days = self.x_due_days or 0
        if not self.x_due_business_days:
            return start + timedelta(days=days)
        return add_business_days(start, days)

    @api.depends(
        "x_invoice_line_ids.parent_state",
        "x_invoice_line_ids.price_subtotal",
        "x_invoice_line_ids.move_id.move_type",
    )
    def _compute_x_invoiced_amount(self):
        for milestone in self:
            total = 0.0
            for line in milestone.x_invoice_line_ids.filtered(lambda l: l.parent_state == "posted"):
                sign = -1 if line.move_id.move_type == "out_refund" else 1
                # Sin impuestos: el hito se pacta neto y un impuesto añadido no debe agotarlo.
                total += sign * line.price_subtotal
            milestone.x_invoiced_amount = total

    @api.depends("x_allocation_ids.x_amount", "x_allocation_ids.x_counts")
    def _compute_x_paid_amount(self):
        for milestone in self:
            counted = milestone.x_allocation_ids.filtered("x_counts")
            milestone.x_paid_amount = sum(counted.mapped("x_amount"))

    @api.depends("x_net_amount", "x_invoiced_amount", "x_paid_amount")
    def _compute_x_balances(self):
        for milestone in self:
            milestone.x_to_invoice_amount = max(milestone.x_net_amount - milestone.x_invoiced_amount, 0.0)
            milestone.x_remaining_amount = milestone.x_net_amount - milestone.x_paid_amount

    @api.depends(
        "x_is_active",
        "x_net_amount",
        "x_invoiced_amount",
        "x_paid_amount",
        "x_condition_met",
        "x_manual_block",
        "x_exception_eligible",
        "x_trigger_type",
    )
    def _compute_x_state(self):
        for milestone in self:
            milestone.x_state = milestone._swd_state()

    def _swd_state(self):
        """Existing is not the same as ready to bill: the state follows events and money."""
        net, paid, invoiced = self.x_net_amount, self.x_paid_amount, self.x_invoiced_amount
        if not self.x_is_active:
            return "planned"
        if net > 0 and float_compare(paid, net, precision_digits=2) >= 0:
            return "paid"
        if paid > 0:
            return "partially_paid"
        if net > 0 and float_compare(invoiced, net, precision_digits=2) >= 0:
            return "invoiced"
        if invoiced > 0:
            return "partially_invoiced"
        if self._swd_is_blocked() and not self.x_exception_eligible:
            return "blocked"
        if self.x_condition_met or self.x_exception_eligible:
            return "eligible"
        return "planned"

    def _swd_is_blocked(self):
        """Extended by operations: open punch items or failed inspections also block."""
        return self.x_manual_block

    def _compute_x_agreement_label(self):
        for milestone in self:
            source = milestone.x_change_order_id or milestone.x_contract_id
            milestone.x_agreement_label = source.display_name if source else ""

    @api.depends("x_name", "x_contract_id", "x_change_order_id")
    def _compute_display_name(self):
        for milestone in self:
            source = milestone.x_change_order_id or milestone.x_contract_id
            prefix = source.x_title if source else ""
            milestone.display_name = f"{prefix} — {milestone.x_name}" if prefix else milestone.x_name

    # ------------------------------------------------------------------
    # ORM guards
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        milestones = super().create(vals_list)
        milestones._swd_check_schedule_editable()
        if not self.env.context.get("swd_schedule_write"):
            milestones.filtered(lambda m: not m.x_is_active)._swd_redistribute_sources()
        return milestones

    def write(self, vals):
        if EXCEPTION_FIELDS & set(vals) and not self.env.context.get("swd_exception_write"):
            raise UserError(self.env._("Billing exceptions are authorized by a manager with a reason."))
        if FROZEN_FIELDS & set(vals) and not self.env.context.get("swd_schedule_write"):
            self._swd_check_schedule_editable()
        result = super().write(vals)
        if (SCHEDULE_FIELDS - {"x_amount"}) & set(vals) and not self.env.context.get("swd_schedule_write"):
            self._swd_redistribute_sources()
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_only_inactive(self):
        if any(m.x_is_active for m in self) and not self.env.context.get("swd_force_write"):
            raise UserError(self.env._("Milestones of signed agreements cannot be deleted."))

    def _swd_check_schedule_editable(self):
        if self.env.context.get("swd_force_write"):
            return
        if any(m.x_is_active for m in self):
            raise UserError(
                self.env._("The schedule of a signed agreement is frozen; changes need an approved amendment.")
            )
        if any(m._swd_source_is_sent() for m in self):
            raise UserError(
                self.env._("The payment schedule was already sent to the client; create a new revision to change it.")
            )

    def _swd_source_is_sent(self):
        """Verdadero si el contrato u orden de cambio ya salió hacia el cliente y no admite cambios."""
        self.ensure_one()
        if self.x_change_order_id:
            return self.x_change_order_id.x_state not in ORDER_EDITABLE
        return bool(self.x_contract_id) and self.x_contract_id.x_state not in CONTRACT_EDITABLE

    def _swd_redistribute_sources(self):
        orders = self.mapped("x_change_order_id")
        contracts = self.filtered(lambda m: not m.x_change_order_id).mapped("x_contract_id")
        orders._swd_distribute_schedule()
        contracts._swd_distribute_schedule()

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def _swd_mark_condition_met(self, date=None):
        self.write({"x_condition_met": True, "x_condition_date": date or fields.Date.context_today(self)})

    def action_mark_condition_met(self):
        self._swd_mark_condition_met()

    def action_clear_condition(self):
        if any(m.x_invoiced_amount for m in self):
            raise UserError(self.env._("An invoiced milestone keeps its release evidence."))
        self.write({"x_condition_met": False, "x_condition_date": False})

    def action_open_exception_wizard(self):
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Authorize billing exception"),
            "res_model": "swd.reason.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_x_action": "milestone_exception",
                "default_x_res_model": self._name,
                "default_x_res_ids": ",".join(str(i) for i in self.ids),
            },
        }

    def _swd_is_billable(self):
        """Listo para facturar: firmado, con saldo por facturar y condición cumplida sin bloqueos.

        No depende del estado de pago: un anticipo recibido antes de la factura no impide facturarla.
        """
        self.ensure_one()
        if not self.x_is_active or self.x_to_invoice_amount <= 0:
            return False
        if self.x_exception_eligible:
            return True
        return self.x_condition_met and not self._swd_is_blocked() and not self.x_manual_block

    def _swd_grant_exception(self, reason):
        if not self.env.user.has_group("swd_base.group_swd_manager"):
            raise UserError(self.env._("Only an owner/manager can authorize a billing exception."))
        self.with_context(swd_exception_write=True).write(
            {"x_exception_eligible": True, "x_exception_reason": reason, "x_exception_user_id": self.env.uid}
        )
        for milestone in self:
            milestone.message_post(body=self.env._("Billing exception authorized: %s", reason))

    @api.model
    def _cron_swd_date_triggers(self):
        """Calendar milestones become eligible on their date; event milestones wait for evidence."""
        today = fields.Date.context_today(self)
        due = self.search(
            [
                ("x_trigger_type", "=", "date"),
                ("x_condition_met", "=", False),
                ("x_planned_date", "<=", today),
                ("x_is_active", "=", True),
            ]
        )
        for milestone in due:
            milestone._swd_mark_condition_met(milestone.x_planned_date)
