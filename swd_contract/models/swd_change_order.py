from markupsafe import escape

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

from .swd_contract_line import UOM_SELECTION

CO_STATES = [
    ("draft", "Draft"),
    ("sent", "Sent for signature"),
    ("revision_requested", "Revision requested"),
    ("approved", "Approved / signed"),
    ("rejected", "Rejected"),
    ("superseded", "Superseded"),
    ("cancelled", "Cancelled"),
]
CO_ORIGINS = [
    ("owner", "Owner request"),
    ("site", "Field / site condition"),
    ("engineering", "Engineering / association"),
    ("concealed", "Concealed condition"),
    ("product_change", "Product change"),
    ("code", "Code-driven discovery"),
    ("plan_revision", "Plan revision"),
]
EDITABLE = ("draft", "revision_requested")


class SwdChangeOrder(models.Model):
    _name = "swd.change.order"
    _description = "Change Order"
    _inherit = ["mail.thread", "mail.activity.mixin", "swd.signable.mixin"]
    _rec_name = "x_name"
    _order = "x_project_id, x_number desc, x_revision desc"

    x_name = fields.Char(string="Number", readonly=True, copy=False, default="/")
    x_number = fields.Integer(string="Order no.", readonly=True, copy=False)
    x_revision = fields.Integer(string="Revision", default=1, readonly=True, copy=False)
    x_title = fields.Char(string="Title", required=True, translate=True, tracking=True)
    x_project_id = fields.Many2one(
        "project.project", string="Project", required=True, index=True, domain=[("x_is_swd", "=", True)]
    )
    x_contract_id = fields.Many2one(
        "swd.contract", string="Affected contract", index=True,
        domain="[('x_project_id', '=', x_project_id), ('x_state', 'in', ('signed', 'closed'))]",
    )
    x_partner_id = fields.Many2one(related="x_project_id.partner_id", store=True, string="Client")
    x_company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True, string="Company")
    x_currency_id = fields.Many2one(related="x_company_id.currency_id")
    x_origin = fields.Selection(CO_ORIGINS, string="Origin", default="owner", required=True)
    x_reason = fields.Html(string="Reason", translate=True)
    x_date = fields.Date(string="Date", default=fields.Date.context_today)
    x_state = fields.Selection(CO_STATES, string="Status", default="draft", tracking=True, copy=False)
    x_line_ids = fields.One2many("swd.change.order.line", "x_change_order_id", string="Scope lines", copy=True)
    x_extra_scope_html = fields.Html(string="Additional included work", translate=True)
    x_pricing_mode = fields.Selection(
        [("lines", "Fixed prices"), ("cost_plus", "Cost + contractor fee")],
        default="lines",
        required=True,
        string="Pricing",
    )
    x_direct_cost = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", string="Direct cost", currency_field="x_currency_id")
    x_markup_percent = fields.Float(
        string="Contractor fee %", default=lambda self: self.env.company.x_swd_default_markup
    )
    x_fee_amount = fields.Monetary(
        string="Contractor fee", compute="_compute_x_amount", store=True, currency_field="x_currency_id"
    )
    x_amount = fields.Monetary(
        string="Amount", compute="_compute_x_amount", store=True, currency_field="x_currency_id", tracking=True
    )
    x_internal_cost = fields.Monetary(
        groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting",
        string="Internal cost", compute="_compute_x_amount", store=True, currency_field="x_currency_id"
    )
    x_approved_amount = fields.Monetary(
        string="Approved amount", readonly=True, copy=False, currency_field="x_currency_id",
        help="Frozen at approval: the single source of value for this change.",
    )
    x_markup_warning = fields.Boolean(compute="_compute_x_markup_warning", string="Markup warning")
    x_added_days = fields.Integer(string="Added working days")
    x_payment_terms_text = fields.Char(string="Payment terms", translate=True)
    x_milestone_ids = fields.One2many("swd.milestone", "x_change_order_id", string="Payment schedule", copy=False)
    x_photo_ids = fields.Many2many(
        "ir.attachment", "swd_change_order_photo_rel", "change_order_id", "attachment_id", string="Photos"
    )
    x_sign_evidence_ids = fields.Many2many(
        "ir.attachment", "swd_change_order_sign_evidence_rel", "change_order_id", "attachment_id",
        string="Signature evidence", copy=False,
    )
    x_previous_id = fields.Many2one("swd.change.order", string="Replaces", readonly=True, copy=False)
    x_next_id = fields.Many2one("swd.change.order", string="Replaced by", readonly=True, copy=False)
    x_client_comment = fields.Text(string="Client comment", readonly=True, copy=False)
    x_rejection_reason = fields.Text(string="Rejection reason", readonly=True, copy=False)
    x_version_ids = fields.One2many("swd.document.version", "x_change_order_id", string="Versions")
    x_portal_visible = fields.Boolean(string="Visible on portal", default=True)

    @api.depends(
        "x_pricing_mode", "x_direct_cost", "x_markup_percent",
        "x_line_ids.x_subtotal", "x_line_ids.x_cost_subtotal", "x_line_ids.x_no_fee",
    )
    def _compute_x_amount(self):
        """Con honorario, la base son las líneas que ve el cliente; sin líneas, el costo directo interno."""
        for order in self:
            lines, cost_plus = order.x_line_ids, order.x_pricing_mode == "cost_plus"
            base = sum(lines.mapped("x_subtotal"))
            cost = sum(lines.mapped("x_cost_subtotal"))
            fee = order._swd_fee(lines, order.x_markup_percent) if cost_plus else 0.0
            if cost_plus and not lines:
                base = cost = order.x_direct_cost
                fee = order.x_currency_id.round(base * order.x_markup_percent / 100.0)
            order.x_fee_amount = fee
            order.x_amount = base + fee
            order.x_internal_cost = cost or (base if cost_plus else 0.0)

    @api.depends("x_markup_percent", "x_pricing_mode", "x_contract_id.x_markup_cap")
    def _compute_x_markup_warning(self):
        """El tope se pacta en cada contrato; sin contrato vale el de la empresa."""
        for order in self:
            cap = order.x_contract_id.x_markup_cap if order.x_contract_id else self.env.company.x_swd_markup_cap
            order.x_markup_warning = order.x_pricing_mode == "cost_plus" and order.x_markup_percent > cap

    @api.depends("x_name", "x_title", "x_revision")
    def _compute_display_name(self):
        for order in self:
            rev = f" (rev {order.x_revision})" if order.x_revision > 1 else ""
            order.display_name = f"{order.x_name}{rev} — {order.x_title or ''}"

    @api.onchange("x_project_id")
    def _onchange_x_project_id(self):
        """Propone el contrato principal firmado: es el caso normal y evita un dato más."""
        if self.x_contract_id.x_project_id != self.x_project_id:
            self.x_contract_id = self.x_project_id._swd_main_contract()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("x_name", "/") == "/":
                vals["x_name"] = self.env["ir.sequence"].next_by_code("swd.change.order") or "/"
            if not vals.get("x_number") and vals.get("x_project_id"):
                vals["x_number"] = self._swd_next_number(vals["x_project_id"])
        return super().create(vals_list)

    def _swd_next_number(self, project_id):
        orders = self.with_context(active_test=False).search([("x_project_id", "=", project_id)])
        return max(orders.mapped("x_number") or [0]) + 1

    def write(self, vals):
        if {"x_state", "x_approved_amount"} & set(vals) and not self.env.context.get("swd_force_write"):
            raise UserError(self.env._("The change order status changes only through its action buttons."))
        protected = {"x_line_ids", "x_direct_cost", "x_markup_percent", "x_pricing_mode", "x_project_id", "x_contract_id"}
        if protected & set(vals) and not self.env.context.get("swd_force_write"):
            if any(order.x_state not in EDITABLE for order in self):
                raise UserError(self.env._("Sent or approved change orders are frozen; create a new revision."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_drafts(self):
        if any(order.x_state not in ("draft", "cancelled") for order in self):
            raise UserError(self.env._("Only draft or cancelled change orders can be deleted."))

    # ------------------------------------------------------------------
    # Signable hooks
    # ------------------------------------------------------------------
    def _swd_schedule_base(self):
        self.ensure_one()
        return self.x_approved_amount if self.x_state == "approved" else self.x_amount

    def _swd_schedule_milestones(self):
        return self.x_milestone_ids

    def _swd_report_xmlid(self):
        return "swd_contract.action_report_swd_change_order"

    def _swd_version_domain(self):
        return [("x_change_order_id", "=", self.id)]

    def _swd_version_vals(self):
        rows = "".join(
            f"<tr><td>{escape(line.x_name or '')}</td><td style='text-align:right'>{line.x_subtotal:,.2f}</td></tr>"
            for line in self.x_line_ids
        )
        if self.x_line_ids:
            rows += self._swd_fee_row_html(self.x_markup_percent, self.x_fee_amount)
        return {
            "x_change_order_id": self.id,
            "x_contract_id": self.x_contract_id.id,
            "x_amount": self.x_amount,
            # Título y líneas se escapan; el motivo ya es HTML saneado por el campo.
            "x_snapshot_html": (
                f"<h3>{escape(self.x_title or '')}</h3>{self.x_reason or ''}<table class='table'>{rows}</table>"
            ),
        }

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_send(self):
        for order in self:
            if order.x_state not in ("draft", "revision_requested"):
                raise UserError(self.env._("Only draft orders or requested revisions can be sent."))
            if not float_compare(order.x_amount, 0.0, precision_digits=2):
                raise UserError(self.env._("The change order has no amount."))
            order._swd_ensure_default_schedule()
            order._swd_check_schedule()
            order._swd_snapshot_version("sent")
            order.with_context(swd_force_write=True).write({"x_state": "sent"})
            order.message_post(body=self.env._("Change order sent to the authorized signer."))
            order._swd_email_client()

    def _swd_ensure_default_schedule(self):
        """A change with no explicit schedule is billed once, upon completion."""
        if self.x_milestone_ids or self.x_amount <= 0:
            return
        self.env["swd.milestone"].create(
            {
                "x_change_order_id": self.id,
                "x_contract_id": self.x_contract_id.id,
                "x_name": self.env._("Upon completion"),
                "x_percent": 100.0,
                "x_trigger_type": "completion",
            }
        )

    def _swd_sign(self, sign_data):
        """Approve once: freeze version, activate amount and schedule. Repeating never duplicates."""
        self.ensure_one()
        if self.x_state == "approved":
            raise UserError(self.env._("%s is already approved.", self.display_name))
        if self.x_state != "sent":
            raise UserError(self.env._("Only the current version sent for signature can be approved."))
        self._swd_check_schedule()
        self._swd_store_signature(sign_data)
        self.with_context(swd_force_write=True).write(
            {"x_approved_amount": self.x_amount, "x_state": "approved"}
        )
        self._swd_distribute_schedule()
        self.x_milestone_ids.filtered(lambda m: m.x_trigger_type == "signing")._swd_mark_condition_met(
            fields.Datetime.to_datetime(self.x_signed_date).date()
        )
        self._swd_after_approve()
        return True

    def _swd_after_approve(self):
        """Extended by operations to create field tasks once."""
        self.message_post(body=self.env._("Change order approved by %s.", self.x_signed_by_name))

    def action_open_sign_wizard(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Record signature"),
            "res_model": "swd.sign.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_x_res_model": self._name, "default_x_res_id": self.id},
        }

    def _swd_request_revision(self, comment):
        self.ensure_one()
        if self.x_state != "sent":
            raise UserError(self.env._("Only a sent change order can be returned for revision."))
        self.with_context(swd_force_write=True).write({"x_state": "revision_requested", "x_client_comment": comment})
        self.message_post(body=self.env._("Revision requested: %s", comment or ""))

    def _swd_reject(self, reason):
        self.ensure_one()
        if self.x_state not in ("sent", "revision_requested"):
            raise UserError(self.env._("Only pending change orders can be rejected."))
        self.with_context(swd_force_write=True).write({"x_state": "rejected", "x_rejection_reason": reason})
        self.message_post(body=self.env._("Change order rejected: %s", reason or ""))

    def action_reject(self):
        return self._swd_reason_wizard("co_reject")

    def action_request_revision(self):
        return self._swd_reason_wizard("co_revision")

    def _swd_reason_wizard(self, action):
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Reason"),
            "res_model": "swd.reason.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_x_action": action,
                "default_x_res_model": self._name,
                "default_x_res_ids": ",".join(str(i) for i in self.ids),
            },
        }

    def action_new_revision(self):
        """The previous version stays readable but can never be accepted by mistake."""
        self.ensure_one()
        if self.x_state not in ("sent", "revision_requested"):
            raise UserError(self.env._("Revisions are created from a sent order or a requested revision."))
        new = self.copy(
            {
                "x_name": self.x_name,
                "x_number": self.x_number,
                "x_revision": self.x_revision + 1,
                "x_previous_id": self.id,
            }
        )
        for milestone in self.x_milestone_ids:
            milestone.copy({"x_change_order_id": new.id})
        self.with_context(swd_force_write=True).write({"x_state": "superseded", "x_next_id": new.id})
        self.x_version_ids.sudo().filtered(lambda v: v.x_state == "sent").write({"x_state": "superseded"})
        return {"type": "ir.actions.act_window", "res_model": self._name, "res_id": new.id, "view_mode": "form"}

    def action_cancel(self):
        if any(order.x_state == "approved" for order in self):
            raise UserError(self.env._("An approved change order is reversed with a new decreasing change order."))
        self.with_context(swd_force_write=True).write({"x_state": "cancelled"})

    def action_reset_draft(self):
        self.filtered(lambda o: o.x_state in ("cancelled", "rejected")).with_context(swd_force_write=True).write(
            {"x_state": "draft"}
        )

    def _swd_agreement_row(self):
        self.ensure_one()
        return {
            "record": self,
            "code": self.x_name,
            "title": self.x_title,
            "kind": "co",
            "date": self.x_signed_date.date() if self.x_signed_date else self.x_date,
            "value": self.x_approved_amount if self.x_state == "approved" else self.x_amount,
            "original": self.x_approved_amount,
            "credit": 0.0,
            "paid": sum(self.x_milestone_ids.mapped("x_paid_amount")),
            "invoiced": sum(self.x_milestone_ids.mapped("x_invoiced_amount")),
            "pending": self.x_state != "approved",
            "state": self.x_state,
        }


class SwdChangeOrderLine(models.Model):
    _name = "swd.change.order.line"
    _description = "Change Order Line"
    _order = "x_change_order_id, x_sequence, id"
    _rec_name = "x_name"

    x_change_order_id = fields.Many2one("swd.change.order", required=True, ondelete="cascade", index=True, string="Change order")
    x_sequence = fields.Integer(default=10, string="Sequence")
    x_name = fields.Text(string="Description", required=True, translate=True)
    x_quantity = fields.Float(string="Qty", default=1.0)
    x_uom = fields.Selection(UOM_SELECTION, string="Unit", default="ls", required=True)
    x_price_unit = fields.Monetary(string="Unit price", currency_field="x_currency_id")
    x_subtotal = fields.Monetary(
        string="Amount", compute="_compute_x_subtotal", store=True, currency_field="x_currency_id"
    )
    x_no_fee = fields.Boolean(string="No fee", help="Billed at cost: the contractor fee is not applied to this line.")
    x_unit_cost = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", string="Unit cost", currency_field="x_currency_id")
    x_cost_subtotal = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_subtotal", store=True, currency_field="x_currency_id", string="Cost subtotal")
    x_currency_id = fields.Many2one(related="x_change_order_id.x_currency_id")

    def _swd_uom_label(self):
        """Unidad visible y traducida para documentos y portal."""
        return dict(self._fields["x_uom"]._description_selection(self.env)).get(self.x_uom, "")

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._swd_check_editable()
        return lines

    def write(self, vals):
        self._swd_check_editable()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_check_editable(self):
        self._swd_check_editable()

    def _swd_check_editable(self):
        """Lo que el cliente vio al recibir la orden no cambia: las líneas se congelan al enviarla."""
        if self.env.context.get("swd_force_write"):
            return
        locked = self.mapped("x_change_order_id").filtered(lambda o: o.x_state not in EDITABLE)
        if locked:
            raise UserError(self.env._("%s is frozen; create a new revision.", locked[0].display_name))

    @api.depends("x_quantity", "x_price_unit", "x_unit_cost")
    def _compute_x_subtotal(self):
        for line in self:
            line.x_subtotal = line.x_quantity * line.x_price_unit
            line.x_cost_subtotal = line.x_quantity * line.x_unit_cost
