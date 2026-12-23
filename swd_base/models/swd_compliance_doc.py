from datetime import timedelta

from odoo import api, fields, models


class SwdComplianceDoc(models.Model):
    _name = "swd.compliance.doc"
    _description = "Compliance Document (insurance, license, exemption)"
    _inherit = ["mail.thread"]
    _rec_name = "x_name"
    _order = "x_expiration_date"

    x_name = fields.Char(string="Document", required=True, translate=True)
    x_kind = fields.Selection(
        [
            ("insurance", "Insurance"),
            ("license", "License"),
            ("exemption", "Exemption"),
            ("certificate", "Certificate"),
            ("other", "Other"),
        ],
        string="Kind",
        default="insurance",
        required=True,
    )
    x_reference = fields.Char(string="Policy / number")
    x_holder_id = fields.Many2one("res.partner", string="Holder")
    x_expiration_date = fields.Date(string="Expires", required=True, tracking=True)
    x_required_for_contracts = fields.Boolean(string="Required to sign new contracts", default=True)
    x_portal_visible = fields.Boolean(string="Show on client portal")
    x_attachment_id = fields.Many2one("ir.attachment", string="File")
    x_status = fields.Selection(
        [("current", "Current"), ("expiring", "Expiring soon"), ("expired", "Expired")],
        compute="_compute_x_status",
        string="Status",
    )
    x_days_left = fields.Integer(compute="_compute_x_status", string="Days left")
    x_company_id = fields.Many2one("res.company", default=lambda self: self.env.company, string="Company")

    @api.depends("x_expiration_date")
    def _compute_x_status(self):
        today = fields.Date.context_today(self)
        for doc in self:
            days = (doc.x_expiration_date - today).days if doc.x_expiration_date else 0
            doc.x_days_left = days
            if days < 0:
                doc.x_status = "expired"
            elif days < 60:
                doc.x_status = "expiring"
            else:
                doc.x_status = "current"

    @api.model
    def _swd_expired_required(self):
        """Used to warn before signing contracts: an expired policy is a legal exposure."""
        today = fields.Date.context_today(self)
        return self.search(
            [("x_required_for_contracts", "=", True), ("x_expiration_date", "<", today)]
        )

    @api.model
    def _swd_expiring_domain(self, days=60):
        limit = fields.Date.context_today(self) + timedelta(days=days)
        return [("x_expiration_date", "<=", limit)]
