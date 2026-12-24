from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare

COUNTED_PAYMENT_STATES = ("in_process", "paid")


class AccountPayment(models.Model):
    _inherit = "account.payment"

    x_project_id = fields.Many2one(
        "project.project", string="Project", index=True, domain=[("x_is_swd", "=", True)]
    )
    x_cash_state = fields.Selection(
        [
            ("pending", "Pending verification"),
            ("confirmed", "Confirmed"),
            ("returned", "Returned / bounced"),
        ],
        string="Cash status",
        default="confirmed",
        tracking=True,
        help="Unverified checks or financing approvals are not money received until confirmed.",
    )
    x_swd_method = fields.Selection(
        [("wire", "Wire"), ("ach", "ACH"), ("check", "Check"), ("zelle", "Zelle"),
         ("card", "Card"), ("cash", "Cash"), ("financing", "Financing"), ("other", "Other")],
        string="Received by",
        default="wire",
    )
    x_allocation_ids = fields.One2many("swd.payment.allocation", "x_payment_id", string="Allocations")
    x_allocated_amount = fields.Monetary(
        string="Applied", compute="_compute_x_allocated", store=True, currency_field="currency_id"
    )
    x_unapplied_amount = fields.Monetary(
        string="Unapplied", compute="_compute_x_allocated", store=True, currency_field="currency_id"
    )
    x_counts = fields.Boolean(
        string="Counts as received", compute="_compute_x_counts", store=True,
        help="Posted and cash confirmed.",
    )
    x_possible_duplicate = fields.Boolean(string="Possible duplicate", compute="_compute_x_possible_duplicate")

    @api.depends("state", "x_cash_state")
    def _compute_x_counts(self):
        for payment in self:
            payment.x_counts = payment.state in COUNTED_PAYMENT_STATES and payment.x_cash_state == "confirmed"

    @api.depends("amount", "x_allocation_ids.x_amount", "x_allocation_ids.x_state")
    def _compute_x_allocated(self):
        for payment in self:
            active = payment.x_allocation_ids.filtered(lambda a: a.x_state == "active")
            payment.x_allocated_amount = sum(active.mapped("x_amount"))
            payment.x_unapplied_amount = payment.amount - payment.x_allocated_amount

    @api.depends("memo", "partner_id", "amount")
    def _compute_x_possible_duplicate(self):
        """Repeated bank references are flagged; imports must stay idempotent."""
        for payment in self:
            if not payment.memo or not payment.partner_id:
                payment.x_possible_duplicate = False
                continue
            domain = [
                ("memo", "=", payment.memo),
                ("partner_id", "=", payment.partner_id.id),
                ("state", "!=", "canceled"),
            ]
            if payment.id:
                domain.append(("id", "!=", payment.id))
            payment.x_possible_duplicate = bool(self.search_count(domain, limit=1))

    @api.constrains("amount", "x_allocation_ids")
    def _check_x_allocation_total(self):
        for payment in self:
            if float_compare(payment.x_allocated_amount, payment.amount, precision_digits=2) > 0:
                raise ValidationError(
                    self.env._(
                        "Payment %(p)s: applied %(a).2f is more than the %(r).2f received.",
                        p=payment.display_name,
                        a=payment.x_allocated_amount,
                        r=payment.amount,
                    )
                )

    # ------------------------------------------------------------------
    # Facturas: lo aplicado a un hito también salda su factura
    # ------------------------------------------------------------------
    def write(self, vals):
        result = super().write(vals)
        if "x_cash_state" in vals:
            self.filtered(lambda p: not p.x_counts)._swd_unmatch_invoices()
            self._swd_match_invoices()
        return result

    def _swd_receivable_line(self):
        return self.move_id.line_ids.filtered(lambda l: l.account_id.account_type == "asset_receivable")[:1]

    def _swd_match_invoices(self):
        """Concilia hasta lo aplicado en cada factura; repetirlo no aplica el dinero dos veces."""
        for payment in self.sudo().filtered("x_counts"):
            active = payment.x_allocation_ids.filtered(lambda a: a.x_state == "active")
            for invoice, allocations in active.grouped(lambda a: a._swd_invoice()).items():
                if invoice:
                    payment._swd_match_invoice(invoice, sum(allocations.mapped("x_amount")))

    def _swd_match_invoice(self, invoice, amount):
        credit = self._swd_receivable_line()
        debit = invoice.line_ids.filtered(lambda l: l.account_id == credit.account_id)[:1]
        done = sum(credit.matched_debit_ids.filtered(lambda p: p.debit_move_id == debit).mapped("amount"))
        open_amount = min(-credit.amount_residual, debit.amount_residual)
        pending = min(amount - done, open_amount)
        if float_compare(pending, 0.0, precision_digits=2) <= 0:
            return
        if float_compare(pending, open_amount, precision_digits=2) == 0:
            (credit + debit).reconcile()
            return
        self.env["account.partial.reconcile"].create({
            "debit_move_id": debit.id, "credit_move_id": credit.id, "amount": pending,
            "debit_amount_currency": pending, "credit_amount_currency": pending,
        })

    def _swd_unmatch_invoices(self, invoices=None):
        partials = self.sudo().mapped(lambda p: p._swd_receivable_line().matched_debit_ids)
        if invoices is not None:
            partials = partials.filtered(lambda p: p.debit_move_id.move_id in invoices)
        partials.unlink()

    def action_swd_confirm_cash(self):
        self.write({"x_cash_state": "confirmed"})

    def action_swd_mark_returned(self):
        """A returned payment keeps its evidence; balances recalculate without deleting anything."""
        for payment in self:
            payment.x_cash_state = "returned"
            payment.message_post(body=self.env._("Payment marked as returned. Allocations no longer count."))

    def action_swd_email_receipt(self):
        self.ensure_one()
        project = self.x_project_id
        name = self.with_context(lang=project.partner_id.lang).env._("Receipt %s.pdf", (self.name or "").replace("/", "-"))
        attachment = project._swd_pdf_attachment("swd_contract.report_swd_payment_receipt", self, name)
        return project._swd_compose_action(self, self.env.ref("swd_contract.mail_template_receipt"), attachment)

    def action_swd_open_receipt(self):
        return self.env.ref("swd_contract.action_report_swd_payment_receipt").report_action(self)
