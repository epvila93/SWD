from odoo import api, fields, models
from odoo.tools import formataddr


class ResCompany(models.Model):
    _inherit = "res.company"

    x_swd_short_name = fields.Char(string="Short name", default="SWD")
    x_swd_licenses = fields.Char(string="Licenses")
    x_swd_signer_name = fields.Char(string="Authorized signer")
    x_swd_estimate_email = fields.Char(
        string="Estimates email", help="Estimates are sent from this address and replies come back to it.")
    x_swd_estimate_from = fields.Char(compute="_compute_x_swd_estimate_from", string="Estimates sender")
    x_swd_accent_color = fields.Char(string="Accent color", default="#0E6F63")
    x_swd_default_markup = fields.Float(string="Default CO markup (%)", default=15.0)
    x_swd_markup_cap = fields.Float(
        string="CO markup cap (%)",
        default=15.0,
        help="Change orders above this markup show a warning: most contracts cap overhead and profit.",
    )
    x_swd_bank_name = fields.Char(string="Bank name")
    x_swd_bank_routing = fields.Char(groups="swd_base.group_swd_accounting", string="Routing number")
    x_swd_bank_account = fields.Char(groups="swd_base.group_swd_accounting", string="Account number")
    x_swd_fraud_phone = fields.Char(
        string="Payment verification phone",
        help="Shown to clients next to the wire-fraud warning on the portal.",
    )
    x_swd_routing_masked = fields.Char(compute="_compute_x_swd_masked", string="Routing masked")
    x_swd_account_masked = fields.Char(compute="_compute_x_swd_masked", string="Account masked")

    @api.depends("x_swd_estimate_email", "email", "name")
    def _compute_x_swd_estimate_from(self):
        """El cliente recibe el estimado de la empresa, no del correo personal de quien lo hizo."""
        for company in self:
            address = company.x_swd_estimate_email or company.email
            company.x_swd_estimate_from = formataddr((company.name, address)) if address else False

    def _compute_x_swd_masked(self):
        for company in self:
            company.x_swd_routing_masked = self._swd_mask(company.x_swd_bank_routing)
            company.x_swd_account_masked = self._swd_mask(company.x_swd_bank_account)

    @staticmethod
    def _swd_mask(value):
        """Bank data is shown masked everywhere: wire fraud is the main loss in residential work."""
        if not value:
            return ""
        return "•" * max(len(value) - 4, 4) + value[-4:]
