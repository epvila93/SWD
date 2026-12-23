from markupsafe import escape

from odoo import api, fields, models
from odoo.exceptions import UserError

CONTRACT_STATES = [
    ("draft", "Draft"),
    ("sent", "Sent"),
    ("negotiation", "In negotiation"),
    ("signed", "Signed / active"),
    ("rejected", "Rejected"),
    ("superseded", "Superseded"),
    ("cancelled", "Cancelled"),
    ("closed", "Closed"),
]
ACTIVE_STATES = ("signed", "closed")
EDITABLE_STATES = ("draft", "negotiation")
PROTECTED_FIELDS = {
    "x_line_ids",
    "x_fee_percent",
    "x_markup_cap",
    "x_signed_amount",
    "x_scope_html",
    "x_exclusions_html",
    "x_warranty_html",
    "x_terms_html",
    "x_project_id",
    "x_company_id",
    "x_contract_type",
}
SIGNATURE_FIELDS = (
    "x_signed_by_name", "x_signed_partner_id", "x_signature", "x_signed_date", "x_signed_ip", "x_signed_channel",
)


class SwdContract(models.Model):
    _name = "swd.contract"
    _description = "Construction Contract"
    _inherit = ["mail.thread", "mail.activity.mixin", "swd.signable.mixin"]
    _rec_name = "x_name"
    _order = "x_project_id, x_sequence, id"

    x_name = fields.Char(string="Number", readonly=True, copy=False, default="/")
    x_sequence = fields.Integer(default=10, string="Sequence")
    x_title = fields.Char(string="Title", required=True, translate=True, tracking=True)
    x_project_id = fields.Many2one(
        "project.project", string="Project", required=True, index=True, tracking=True,
        domain=[("x_is_swd", "=", True)],
    )
    x_partner_id = fields.Many2one(
        related="x_project_id.partner_id", string="Legal client", store=True, readonly=True
    )
    x_property_id = fields.Many2one(related="x_project_id.x_property_id", store=True)
    x_signer_id = fields.Many2one("res.partner", string="Authorized signer")
    x_company_id = fields.Many2one(
        "res.company", string="Issuing company", required=True, default=lambda self: self.env.company
    )
    x_currency_id = fields.Many2one(related="x_company_id.currency_id", string="Currency")
    x_contractor_id = fields.Many2one(
        "res.partner", string="Contractor of record", help="Licensed contractor / permit holder for this agreement."
    )
    x_responsible_id = fields.Many2one("res.users", string="Responsible", default=lambda self: self.env.user)
    x_contract_type = fields.Selection(
        [("main", "Main contract"), ("additional", "Additional contract")],
        string="Type",
        default="main",
        required=True,
    )
    x_state = fields.Selection(CONTRACT_STATES, string="Status", default="draft", tracking=True, copy=False)
    x_template_id = fields.Many2one("swd.terms.template", string="Terms template")
    x_estimate_id = fields.Many2one("sale.order", string="Origin estimate", copy=False)
    x_date = fields.Date(string="Contract date", default=fields.Date.context_today)
    x_valid_until = fields.Date(string="Offer valid until")
    x_target_date = fields.Date(string="Completion target")
    x_duration_text = fields.Char(string="Estimated duration", translate=True)
    x_portal_visible = fields.Boolean(string="Visible on portal", default=True)

    x_line_ids = fields.One2many("swd.contract.line", "x_contract_id", string="Scope lines", copy=True)
    x_scope_html = fields.Html(string="Scope of work")
    x_exclusions_html = fields.Html(string="Exclusions")
    x_warranty_html = fields.Html(string="Warranty")
    x_terms_html = fields.Html(string="Terms & conditions")
    x_payment_terms_note = fields.Char(string="Invoice terms", default="Due within 3 business days of billing")

    x_milestone_ids = fields.One2many(
        "swd.milestone", "x_contract_id", string="Payment schedule",
        domain=[("x_change_order_id", "=", False)], copy=False,
    )
    x_all_milestone_ids = fields.One2many("swd.milestone", "x_contract_id", string="All milestones")
    x_change_order_ids = fields.One2many("swd.change.order", "x_contract_id", string="Change orders")
    x_adjustment_ids = fields.One2many("swd.adjustment", "x_contract_id", string="Credits & adjustments")
    x_version_ids = fields.One2many("swd.document.version", "x_contract_id", string="Versions")
    x_version_count = fields.Integer(compute="_compute_x_version_count", string="Version count")
    x_sign_evidence_ids = fields.Many2many(
        "ir.attachment", "swd_contract_sign_evidence_rel", "contract_id", "attachment_id",
        string="Signature evidence", copy=False,
    )

    x_fee_percent = fields.Float(
        string="Contractor fee %", help="Cost plus: percentage added over the priced lines and shown to the client."
    )
    x_fee_amount = fields.Monetary(
        string="Contractor fee", compute="_compute_x_proposed_amount", store=True, currency_field="x_currency_id"
    )
    x_markup_cap = fields.Float(
        string="Change order markup cap (%)", default=lambda self: self.env.company.x_swd_markup_cap,
        help="Agreed with this client. A change order above it shows a warning.",
    )
    x_proposed_amount = fields.Monetary(
        string="Proposed amount", compute="_compute_x_proposed_amount", store=True, currency_field="x_currency_id"
    )
    x_signed_amount = fields.Monetary(
        string="Original signed amount", readonly=True, copy=False, currency_field="x_currency_id", tracking=True
    )
    x_adjustment_amount = fields.Monetary(
        string="Approved credits", compute="_compute_x_values", store=True, currency_field="x_currency_id"
    )
    x_co_amount = fields.Monetary(
        string="Approved change orders", compute="_compute_x_values", store=True, currency_field="x_currency_id"
    )
    x_base_value = fields.Monetary(
        string="Agreement value", compute="_compute_x_values", store=True, currency_field="x_currency_id",
        help="Signed amount net of approved credits, excluding change orders.",
    )
    x_current_value = fields.Monetary(
        string="Current value", compute="_compute_x_values", store=True, currency_field="x_currency_id",
        help="Signed amount + approved change orders + approved credits. Zero until signed.",
    )
    x_invoiced_amount = fields.Monetary(
        string="Invoiced", compute="_compute_x_money", store=True, currency_field="x_currency_id"
    )
    x_paid_amount = fields.Monetary(
        string="Paid (applied)", compute="_compute_x_money", store=True, currency_field="x_currency_id"
    )
    x_own_paid_amount = fields.Monetary(
        string="Paid on this agreement", compute="_compute_x_money", store=True, currency_field="x_currency_id"
    )
    x_balance = fields.Monetary(
        string="Contract balance", compute="_compute_x_money", store=True, currency_field="x_currency_id"
    )
    x_advance_allocation_ids = fields.One2many(
        "swd.payment.allocation", "x_contract_id", string="Allocations",
    )
    x_internal_cost = fields.Monetary(
        groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting",
        string="Estimated internal cost", compute="_compute_x_proposed_amount", store=True,
        currency_field="x_currency_id",
    )

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------
    @api.depends(
        "x_line_ids.x_subtotal", "x_line_ids.x_included", "x_line_ids.x_cost_subtotal", "x_line_ids.x_no_fee",
        "x_fee_percent",
    )
    def _compute_x_proposed_amount(self):
        for contract in self:
            included = contract.x_line_ids.filtered("x_included")
            contract.x_fee_amount = contract._swd_fee(included, contract.x_fee_percent)
            contract.x_proposed_amount = sum(included.mapped("x_subtotal")) + contract.x_fee_amount
            contract.x_internal_cost = sum(included.mapped("x_cost_subtotal"))

    @api.depends(
        "x_state",
        "x_signed_amount",
        "x_adjustment_ids.x_state",
        "x_adjustment_ids.x_amount",
        "x_change_order_ids.x_state",
        "x_change_order_ids.x_approved_amount",
    )
    def _compute_x_values(self):
        for contract in self:
            adjustments = contract.x_adjustment_ids.filtered(lambda a: a.x_state == "approved")
            orders = contract.x_change_order_ids.filtered(lambda c: c.x_state == "approved")
            contract.x_adjustment_amount = sum(adjustments.mapped("x_amount"))
            contract.x_co_amount = sum(orders.mapped("x_approved_amount"))
            if contract.x_state in ACTIVE_STATES:
                contract.x_base_value = contract.x_signed_amount + contract.x_adjustment_amount
                contract.x_current_value = contract.x_base_value + contract.x_co_amount
            else:
                contract.x_base_value = 0.0
                contract.x_current_value = 0.0

    @api.depends(
        "x_current_value",
        "x_all_milestone_ids.x_invoiced_amount",
        "x_all_milestone_ids.x_paid_amount",
        "x_advance_allocation_ids.x_counts",
        "x_advance_allocation_ids.x_amount",
    )
    def _compute_x_money(self):
        for contract in self:
            milestones = contract.x_all_milestone_ids
            loose = contract.x_advance_allocation_ids.filtered(lambda a: a.x_counts and not a.x_milestone_id)
            loose_paid = sum(loose.mapped("x_amount"))
            own = milestones.filtered(lambda m: not m.x_change_order_id)
            contract.x_invoiced_amount = sum(milestones.mapped("x_invoiced_amount"))
            contract.x_paid_amount = sum(milestones.mapped("x_paid_amount")) + loose_paid
            contract.x_own_paid_amount = sum(own.mapped("x_paid_amount")) + loose_paid
            contract.x_balance = contract.x_current_value - contract.x_paid_amount

    def _compute_x_version_count(self):
        for contract in self:
            contract.x_version_count = len(contract.x_version_ids)

    @api.depends("x_name", "x_title")
    def _compute_display_name(self):
        for contract in self:
            contract.display_name = f"{contract.x_name} — {contract.x_title or ''}"

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("x_name", "/") == "/":
                vals["x_name"] = self.env["ir.sequence"].next_by_code("swd.contract") or "/"
        contracts = super().create(vals_list)
        contracts.filtered(lambda c: c.x_state in EDITABLE_STATES)._swd_distribute_schedule()
        return contracts

    def write(self, vals):
        if "x_state" in vals and not self.env.context.get("swd_force_write"):
            # El estado solo cambia con los botones del flujo: así nadie salta la firma ni la cancelación.
            raise UserError(self.env._("The contract status changes only through its action buttons."))
        if PROTECTED_FIELDS & set(vals) and not self.env.context.get("swd_force_write"):
            locked = self.filtered(lambda c: c.x_state not in EDITABLE_STATES)
            if locked:
                raise UserError(
                    self.env._(
                        "%s is no longer editable. Signed agreements change only through a change order "
                        "or a credit; sent ones through a new revision.",
                        locked[0].display_name,
                    )
                )
        result = super().write(vals)
        if {"x_line_ids", "x_fee_percent"} & set(vals):
            self.filtered(lambda c: c.x_state in EDITABLE_STATES)._swd_distribute_schedule()
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_only_drafts(self):
        if any(c.x_state not in ("draft", "cancelled") for c in self):
            raise UserError(self.env._("Only draft or cancelled contracts can be deleted."))

    # ------------------------------------------------------------------
    # Signable hooks
    # ------------------------------------------------------------------
    def _swd_schedule_base(self):
        self.ensure_one()
        return self.x_signed_amount if self.x_state in ACTIVE_STATES else self.x_proposed_amount

    def _swd_schedule_milestones(self):
        return self.x_milestone_ids

    def _swd_report_xmlid(self):
        return "swd_contract.action_report_swd_contract"

    def _swd_version_domain(self):
        return [("x_contract_id", "=", self.id), ("x_change_order_id", "=", False)]

    def _swd_version_vals(self):
        return {
            "x_contract_id": self.id,
            "x_amount": self.x_proposed_amount,
            "x_snapshot_html": self._swd_snapshot_html(),
        }

    def _swd_snapshot_html(self):
        rows = "".join(
            # Texto escrito por usuarios: se escapa porque la copia se guarda como HTML sin sanear.
            f"<tr><td>{escape(line.x_name or '')}</td><td>{line.x_quantity:g} {escape(line.x_uom or '')}</td>"
            f"<td style='text-align:right'>{line.x_subtotal:,.2f}</td></tr>"
            for line in self.x_line_ids.filtered("x_included")
        )
        rows += self._swd_fee_row_html(self.x_fee_percent, self.x_fee_amount).replace("</td><td", "</td><td></td><td")
        return (
            f"<h3>{escape(self.x_title or '')}</h3><table class='table table-sm'>{rows}</table>"
            f"{self.x_scope_html or ''}{self.x_exclusions_html or ''}"
        )

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def action_apply_template(self):
        """Explicit action: templates never add obligations without the user asking."""
        for contract in self:
            if contract.x_state not in EDITABLE_STATES or not contract.x_template_id:
                continue
            template = contract.x_template_id
            contract.write(
                {
                    "x_scope_html": template.x_scope_html,
                    "x_exclusions_html": template.x_exclusions_html,
                    "x_warranty_html": template.x_warranty_html,
                    "x_terms_html": template.x_terms_html,
                }
            )
            contract.x_milestone_ids.unlink()
            vals = template.x_milestone_ids._swd_milestone_vals()
            contract.write({"x_milestone_ids": [fields.Command.create(v) for v in vals]})
            contract._swd_distribute_schedule()

    def action_recompute_schedule(self):
        self.filtered(lambda c: c.x_state in EDITABLE_STATES + ("sent",))._swd_distribute_schedule()

    def action_send(self):
        for contract in self:
            if contract.x_state not in EDITABLE_STATES + ("sent",):
                raise UserError(self.env._("Only draft or negotiated contracts can be sent."))
            if not contract.x_line_ids.filtered("x_included"):
                raise UserError(self.env._("Add at least one scope line before sending."))
            contract._swd_check_compliance()
            contract._swd_check_schedule()
            contract._swd_snapshot_version("sent")
            contract.with_context(swd_force_write=True).write({"x_state": "sent"})
            contract.message_post(body=self.env._("Contract sent to the client for signature."))
            contract._swd_email_client()

    def _swd_check_compliance(self):
        if self.env.context.get("swd_skip_compliance"):
            return
        expired = self.env["swd.compliance.doc"]._swd_expired_required()
        if expired:
            raise UserError(
                self.env._(
                    "New contracts are blocked while a required compliance document is expired: %s",
                    ", ".join(expired.mapped("x_name")),
                )
            )

    def action_negotiation(self):
        self.filtered(lambda c: c.x_state == "sent").with_context(swd_force_write=True).write(
            {"x_state": "negotiation"}
        )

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

    def _swd_sign(self, sign_data):
        """Single entry point for signing: freezes price and text and activates the schedule once."""
        self.ensure_one()
        if self.x_state == "signed":
            raise UserError(self.env._("%s is already signed.", self.display_name))
        if self.x_state != "sent":
            raise UserError(self.env._("Only the version sent to the client can be signed."))
        self._swd_check_schedule()
        self._swd_store_signature(sign_data)
        self.with_context(swd_force_write=True).write(
            {"x_signed_amount": self.x_proposed_amount, "x_state": "signed"}
        )
        self._swd_distribute_schedule()
        self.x_milestone_ids.filtered(lambda m: m.x_trigger_type == "signing")._swd_mark_condition_met(
            fields.Datetime.to_datetime(self.x_signed_date).date()
        )
        self._swd_after_sign()
        return True

    def _swd_after_sign(self):
        self.message_post(
            body=self.env._("Signed by %(name)s. Value and payment schedule are now active.", name=self.x_signed_by_name)
        )
        accounting = self.env.ref("swd_base.group_swd_accounting").user_ids[:1]
        if accounting:
            self.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=accounting.id,
                summary=self.env._("Contract signed — review deposit invoice"),
            )

    def action_reject(self):
        self.filtered(lambda c: c.x_state in ("sent", "negotiation")).with_context(swd_force_write=True).write(
            {"x_state": "rejected"}
        )

    def action_cancel(self):
        for contract in self:
            if contract.x_state in ACTIVE_STATES and (contract.x_invoiced_amount or contract.x_paid_amount):
                raise UserError(
                    self.env._("%s has invoices or payments; use credit notes and reversals first.", contract.display_name)
                )
        self.with_context(swd_force_write=True).write({"x_state": "cancelled"})

    def action_close(self):
        self.filtered(lambda c: c.x_state == "signed").with_context(swd_force_write=True).write({"x_state": "closed"})

    def action_reset_draft(self):
        # Un contrato cancelado vuelve a borrador sin la firma ni el importe firmado anteriores.
        reset = dict.fromkeys(SIGNATURE_FIELDS, False)
        reset.update({"x_state": "draft", "x_signed_amount": 0.0})
        self.filtered(lambda c: c.x_state in ("sent", "negotiation", "rejected", "cancelled")).with_context(
            swd_force_write=True
        ).write(reset)

    def action_open_versions(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Versions"),
            "res_model": "swd.document.version",
            "view_mode": "list,form",
            "domain": [("x_contract_id", "=", self.id)],
        }

    def action_new_change_order(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "swd.change.order",
            "view_mode": "form",
            "context": {"default_x_project_id": self.x_project_id.id, "default_x_contract_id": self.id},
        }

    # ------------------------------------------------------------------
    # Helpers for portal / reports
    # ------------------------------------------------------------------
    def _swd_agreement_row(self):
        self.ensure_one()
        return {
            "record": self,
            "code": self.x_name,
            "title": self.x_title,
            "kind": "contract",
            "date": self.x_signed_date.date() if self.x_signed_date else self.x_date,
            "value": self.x_base_value if self.x_state in ACTIVE_STATES else self.x_proposed_amount,
            "original": self.x_signed_amount,
            "credit": self.x_adjustment_amount,
            "paid": self.x_own_paid_amount,
            "invoiced": sum(self.x_milestone_ids.mapped("x_invoiced_amount")),
            "pending": self.x_state not in ACTIVE_STATES,
            "state": self.x_state,
        }
