from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.tools import format_amount, format_date

from .swd_signable_mixin import EMAIL_LAYOUT

ACTIVE_CONTRACT = ("signed", "closed")
OPEN_INVOICE_STATES = ("not_paid", "partial")

# Los importes se calculan con sudo (mezclan facturas, pagos y contratos) y se protegen
# en el campo: quien no lleva dinero no puede leerlos ni por la vista ni por RPC.
FINANCIAL_GROUPS = "swd_base.group_swd_sales,swd_base.group_swd_accounting"


class ProjectProject(models.Model):
    _inherit = "project.project"

    x_contract_ids = fields.One2many("swd.contract", "x_project_id", string="Contracts")
    x_change_order_ids = fields.One2many("swd.change.order", "x_project_id", string="Change orders")
    x_milestone_ids = fields.One2many("swd.milestone", "x_project_id", string="Payment milestones")
    # Solo para mostrar: excluye propuestas sin firmar y revisiones sustituidas, que no son obligaciones.
    x_active_milestone_ids = fields.One2many(
        "swd.milestone", "x_project_id", string="Active payment milestones", domain=[("x_is_active", "=", True)],
    )
    x_estimate_ids = fields.One2many("sale.order", "x_project_id", string="Estimates")
    # Las facturas de proveedor comparten el enlace al proyecto: aquí solo van las del cliente.
    x_client_invoice_ids = fields.One2many(
        "account.move", "x_project_id", string="Client invoices", domain=[("move_type", "in", ("out_invoice", "out_refund"))],
    )
    x_allocation_ids = fields.One2many("swd.payment.allocation", "x_project_id", string="Allocations")
    x_invoice_ids = fields.One2many("account.move", "x_project_id", string="Invoices")
    x_payment_ids = fields.One2many("account.payment", "x_project_id", string="Payments")
    x_currency_id = fields.Many2one(
        "res.currency", compute="_compute_x_currency_id", string="Construction currency"
    )

    x_fin_original = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Original value", currency_field="x_currency_id",
    )
    x_fin_changes = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Net changes", currency_field="x_currency_id",
    )
    x_fin_current = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Current contract value", currency_field="x_currency_id",
    )
    x_fin_invoiced = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Invoiced (net)", currency_field="x_currency_id",
    )
    x_fin_received = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Received (confirmed)", currency_field="x_currency_id",
    )
    x_fin_applied = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Applied to agreements", currency_field="x_currency_id",
    )
    x_fin_contract_balance = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Contract balance", currency_field="x_currency_id",
    )
    x_fin_invoice_balance = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Invoice balance (A/R)", currency_field="x_currency_id",
    )
    x_fin_overdue = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Overdue", currency_field="x_currency_id",
    )
    x_fin_to_invoice = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Not yet invoiced", currency_field="x_currency_id",
    )
    x_fin_eligible = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Eligible to invoice", currency_field="x_currency_id",
    )
    x_fin_unapplied = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Unapplied cash", currency_field="x_currency_id",
    )
    x_fin_pending_approval = fields.Monetary(
        compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS,
        string="Proposals pending", currency_field="x_currency_id",
    )
    x_fin_paid_pct = fields.Float(compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS, string="Paid %")
    x_fin_cutoff = fields.Date(compute="_compute_x_fin", compute_sudo=True, groups=FINANCIAL_GROUPS, string="Cut-off date")
    x_ledger_html = fields.Html(compute="_compute_x_ledger_html", compute_sudo=True, groups=FINANCIAL_GROUPS, sanitize=False, string="Ledger by agreement")
    x_contract_count = fields.Integer(compute="_compute_x_counts", compute_sudo=True, string="Contract count")
    x_change_order_count = fields.Integer(compute="_compute_x_counts", compute_sudo=True, string="Change order count")
    x_invoice_count = fields.Integer(compute="_compute_x_counts", compute_sudo=True, string="Invoice count")
    x_estimate_count = fields.Integer(compute="_compute_x_counts", compute_sudo=True, string="Estimate count")
    x_payment_count = fields.Integer(compute="_compute_x_counts", compute_sudo=True, string="Payment count")

    @api.depends("company_id")
    def _compute_x_currency_id(self):
        """Projects may have no company; money still needs a currency to render."""
        for project in self:
            project.x_currency_id = project.company_id.currency_id or self.env.company.currency_id

    def _compute_x_counts(self):
        for project in self:
            project.x_contract_count = len(project.x_contract_ids)
            project.x_change_order_count = len(project.x_change_order_ids)
            project.x_invoice_count = len(project.x_invoice_ids.filtered(lambda m: m.move_type in ("out_invoice", "out_refund")))
            project.x_estimate_count = len(project.x_estimate_ids)
            project.x_payment_count = len(project.x_payment_ids)

    # ------------------------------------------------------------------
    # Financial indicators (spec 6.1). Always derived, never typed in.
    # ------------------------------------------------------------------
    def _compute_x_fin(self):
        for project in self:
            values = project._swd_financials()
            for key, value in values.items():
                project[f"x_fin_{key}"] = value

    def _swd_financials(self, cutoff=None):
        """Return the spec 6.1 indicators at a cut-off date; each answers a different question."""
        self.ensure_one()
        cutoff = cutoff or fields.Date.context_today(self)
        values = self._swd_contract_values()
        values.update(self._swd_cash_values(cutoff))
        values.update(self._swd_invoice_values(cutoff))
        values.update(self._swd_milestone_values())
        values["contract_balance"] = values["current"] - values["applied"]
        values["paid_pct"] = (values["applied"] / values["current"] * 100.0) if values["current"] else 0.0
        values["cutoff"] = cutoff
        return values

    def _swd_contract_values(self):
        contracts = self.x_contract_ids.filtered(lambda c: c.x_state in ACTIVE_CONTRACT)
        loose_orders = self.x_change_order_ids.filtered(lambda o: o.x_state == "approved" and not o.x_contract_id)
        current = sum(contracts.mapped("x_current_value")) + sum(loose_orders.mapped("x_approved_amount"))
        original = sum(contracts.filtered(lambda c: c.x_contract_type == "main").mapped("x_signed_amount"))
        pending = self.x_change_order_ids.filtered(lambda o: o.x_state == "sent")
        return {"original": original, "changes": current - original, "current": current,
                "pending_approval": sum(pending.mapped("x_amount"))}

    def _swd_cash_values(self, cutoff):
        payments = self.x_payment_ids.filtered(lambda p: p.x_counts and p.date <= cutoff)
        received = sum(payments.mapped("amount"))
        applied = sum(self.x_allocation_ids.filtered(lambda a: a.x_counts and a.x_date <= cutoff).mapped("x_amount"))
        return {"received": received, "applied": applied,
                "unapplied": received - sum(payments.mapped("x_allocated_amount"))}

    def _swd_invoice_values(self, cutoff):
        invoices = self._swd_posted_invoices(cutoff)
        open_invoices = invoices.filtered(
            lambda m: m.move_type == "out_invoice" and m.payment_state in OPEN_INVOICE_STATES
        )
        overdue = open_invoices.filtered(lambda m: m.invoice_date_due and m.invoice_date_due < cutoff)
        return {"invoiced": sum(invoices.mapped("amount_total_signed")),
                "invoice_balance": sum(open_invoices.mapped("amount_residual")),
                "overdue": sum(overdue.mapped("amount_residual"))}

    def _swd_milestone_values(self):
        active = self.x_milestone_ids.filtered("x_is_active")
        eligible = active.filtered(lambda m: m.x_state in ("eligible", "partially_invoiced"))
        return {"to_invoice": sum(active.mapped("x_to_invoice_amount")),
                "eligible": sum(eligible.mapped("x_to_invoice_amount"))}

    def _swd_posted_invoices(self, cutoff):
        return self.x_invoice_ids.filtered(
            lambda m: m.state == "posted"
            and m.move_type in ("out_invoice", "out_refund")
            and (m.invoice_date or cutoff) <= cutoff
        )

    def _swd_agreement_rows(self, include_pending=True):
        """Each contract and change order keeps its own value, payments and balance."""
        self.ensure_one()
        rows = []
        visible = ACTIVE_CONTRACT + (("sent",) if include_pending else ())
        for contract in self.x_contract_ids.filtered(lambda c: c.x_state in visible).sorted(
            lambda c: (c.x_contract_type != "main", c.x_sequence, c.id)
        ):
            rows.append(contract._swd_agreement_row())
            orders = contract.x_change_order_ids.filtered(
                lambda o: o.x_state == "approved" or (include_pending and o.x_state == "sent")
            )
            rows.extend(order._swd_agreement_row() for order in orders.sorted("x_number"))
        loose = self.x_change_order_ids.filtered(
            lambda o: not o.x_contract_id and (o.x_state == "approved" or (include_pending and o.x_state == "sent"))
        )
        rows.extend(order._swd_agreement_row() for order in loose.sorted("x_number"))
        for row in rows:
            row["balance"] = 0.0 if row["pending"] else row["value"] - row["paid"]
            row["pct"] = (row["paid"] / row["value"] * 100.0) if row["value"] and not row["pending"] else 0.0
        return rows

    def _compute_x_ledger_html(self):
        for project in self:
            project.x_ledger_html = project._swd_ledger_html()

    def _swd_ledger_html(self):
        rows = self._swd_agreement_rows()
        if not rows:
            return Markup("<p class='text-muted'>%s</p>") % self.env._("No agreements yet.")
        currency = self.x_currency_id or self.env.company.currency_id

        def money(amount):
            return format_amount(self.env, amount, currency)

        body = Markup("").join(self._swd_ledger_row(row, money) for row in rows)
        totals = [r for r in rows if not r["pending"]]
        value, paid = sum(r["value"] for r in totals), sum(r["paid"] for r in totals)
        head = Markup(
            "<div class='table-responsive'><table class='table table-sm o_swd_ledger'><thead><tr><th>%s</th><th class='text-end'>%s</th>"
            "<th class='text-end'>%s</th><th class='text-end'>%s</th><th style='width:160px'>%s</th></tr></thead>"
        ) % (self.env._("Agreement"), self.env._("Value"), self.env._("Paid"), self.env._("Balance"), self.env._("Paid %"))
        foot = Markup(
            "<tfoot><tr class='fw-bold'><td>%s</td><td class='text-end'>%s</td><td class='text-end'>%s</td>"
            "<td class='text-end'>%s</td><td></td></tr></tfoot></table></div>"
        ) % (self.env._("Project total"), money(value), money(paid), money(value - paid))
        return head + Markup("<tbody>") + body + Markup("</tbody>") + foot

    @staticmethod
    def _swd_ledger_row(row, money):
        pct = max(0.0, min(row["pct"], 100.0))
        tag = Markup(" <span class='badge text-bg-warning'>%s</span>") % row["record"]._swd_state_label() if row["pending"] else ""
        bar = Markup(
            "<div class='o_swd_pane'><span class='o_swd_fill' style='width:%.1f%%'></span></div><small class='text-muted'>%.0f%%</small>"
        ) % (pct, pct)
        return Markup(
            "<tr><td><b>%s</b>%s<div class='text-muted small'>%s · %s</div></td>"
            "<td class='text-end'>%s</td><td class='text-end'>%s</td><td class='text-end fw-bold'>%s</td><td>%s</td></tr>"
        ) % (
            escape(row["title"] or ""),
            tag,
            escape(row["code"] or ""),
            escape(format_date(row["record"].env, row["date"]) if row["date"] else ""),
            money(row["value"]),
            money(row["paid"]),
            money(row["balance"]),
            bar,
        )

    # ------------------------------------------------------------------
    # Smart buttons / quick actions
    # ------------------------------------------------------------------
    def _swd_action(self, model, name, extra_domain=None, context=None):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": name,
            "res_model": model,
            "view_mode": "list,form",
            "domain": [("x_project_id", "=", self.id)] + (extra_domain or []),
            "context": dict({"default_x_project_id": self.id}, **(context or {})),
        }

    def _swd_main_contract(self):
        """Contrato firmado al que se aplican los cambios por defecto: el principal, o el primero que haya."""
        signed = self.x_contract_ids.filtered(lambda c: c.x_state == "signed")
        return signed.filtered(lambda c: c.x_contract_type == "main")[:1] or signed[:1]

    # ------------------------------------------------------------------
    # Client emails
    # ------------------------------------------------------------------
    def _swd_email_partners(self, financial=True):
        """Contactos autorizados que pidieron correo; sin accesos al portal, el propio cliente."""
        self.ensure_one()
        accesses = self.x_portal_access_ids.filtered("x_active")
        if financial:
            accesses = accesses.filtered("x_can_view_financials")
        partners = accesses.x_partner_id if self.x_portal_access_ids else self.partner_id
        return partners.filtered(lambda p: p.x_swd_email_docs and p.email)

    def _swd_compose_action(self, record, template, attachment):
        """Abre el correo ya redactado para revisarlo antes de enviarlo."""
        allowed = self.x_portal_access_ids.filtered(lambda a: a.x_active and a.x_can_view_financials).x_partner_id
        partners = self._swd_email_partners() or allowed.filtered("email")[:1] or self.partner_id
        return {
            "type": "ir.actions.act_window", "name": self.env._("Email to client"), "res_model": "mail.compose.message",
            "views": [(False, "form")], "target": "new",
            "context": {
                "default_model": record._name, "default_res_ids": record.ids, "default_template_id": template.id,
                "default_composition_mode": "comment", "default_email_layout_xmlid": EMAIL_LAYOUT,
                "default_partner_ids": partners.ids, "default_attachment_ids": attachment.ids,
                "swd_lang": partners[:1].lang, "swd_invite_project": self.id,
                "swd_first_time": bool(self.x_portal_access_ids._swd_without_user(partners)),
            },
        }

    def _swd_pdf_attachment(self, report, record, name):
        """PDF listo para adjuntar al correo que se está redactando."""
        attachments = self.env["ir.attachment"]
        if self.env.context.get("swd_skip_pdf"):
            return attachments
        pdf, _fmt = self.env["ir.actions.report"]._render_qweb_pdf(report, record.ids)
        return attachments.create({
            "name": name, "raw": pdf, "mimetype": "application/pdf", "res_model": "mail.compose.message", "res_id": 0,
        })

    def action_swd_email_client(self):
        """Estado de cuenta del proyecto en PDF, con enlace al portal."""
        self.ensure_one()
        name = self.with_context(lang=self.partner_id.lang).env._("Statement %s.pdf", self.x_code)
        attachment = self._swd_pdf_attachment("swd_contract.report_swd_statement", self, name)
        return self._swd_compose_action(self, self.env.ref("swd_contract.mail_template_project"), attachment)

    def _swd_open_file(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "res_model": "project.project", "res_id": self.id,
            "views": [(self.env.ref("swd_base.swd_project_view_form").id, "form")], "target": "current",
        }

    def action_swd_new_change_order(self):
        action = self.env["ir.actions.act_window"]._for_xml_id("swd_contract.action_swd_change_order_quick")
        action["context"] = {"default_x_project_id": self.id, "default_x_pricing_mode": "cost_plus"}
        return action

    def action_swd_extra_work(self):
        action = self.env["ir.actions.act_window"]._for_xml_id("swd_contract.action_swd_extra_wizard")
        action["context"] = {"default_x_project_id": self.id}
        return action

    def action_swd_new_contract(self):
        """Contrato adicional en blanco; si nace de un precio ya enviado, conviene convertir el estimado."""
        self.ensure_one()
        kind = "additional" if self.x_contract_ids else "main"
        return {
            "type": "ir.actions.act_window", "name": self.env._("New contract"), "res_model": "swd.contract",
            "views": [(False, "form")], "context": {"default_x_project_id": self.id, "default_x_contract_type": kind},
        }

    def action_swd_new_estimate(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": self.env._("New estimate"), "res_model": "sale.order",
            "views": [(self.env.ref("swd_contract.sale_order_view_form_swd_estimate").id, "form")],
            "context": {
                "default_x_is_estimate": True, "default_x_project_id": self.id, "default_partner_id": self.partner_id.id,
                "default_x_property_id": self.x_property_id.id,
            },
        }

    def action_swd_estimates(self):
        action = self.env["ir.actions.act_window"]._for_xml_id("swd_contract.action_swd_estimate")
        action["domain"] = [("x_project_id", "=", self.id)]
        action["context"] = {"default_x_is_estimate": True, "default_x_project_id": self.id, "default_partner_id": self.partner_id.id}
        return action

    def action_swd_contracts(self):
        return self._swd_action("swd.contract", self.env._("Contracts"))

    def action_swd_change_orders(self):
        return self._swd_action("swd.change.order", self.env._("Change Orders"))

    def action_swd_milestones(self):
        return self._swd_action("swd.milestone", self.env._("Payment Milestones"))

    def action_swd_invoices(self):
        action = self._swd_action(
            "account.move", self.env._("Invoices"), [("move_type", "in", ("out_invoice", "out_refund"))],
            {"default_move_type": "out_invoice", "default_partner_id": self.partner_id.id},
        )
        return action

    def action_swd_payments(self):
        return self._swd_action(
            "account.payment", self.env._("Payments"), [],
            {"default_payment_type": "inbound", "default_partner_type": "customer", "default_partner_id": self.partner_id.id},
        )

    def action_swd_invoice_wizard(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Invoice milestones"),
            "res_model": "swd.invoice.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_x_project_id": self.id},
        }

    def action_swd_record_payment(self):
        """Open the office flow: one bank movement, split across agreements."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Record payment"),
            "res_model": "swd.payment.split.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_x_project_id": self.id},
        }

    def _swd_money(self, amount):
        return format_amount(self.env, amount or 0.0, self.env.company.currency_id)
