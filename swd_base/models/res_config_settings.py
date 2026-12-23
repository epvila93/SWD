from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    x_swd_short_name = fields.Char(related="company_id.x_swd_short_name", readonly=False)
    x_swd_licenses = fields.Char(related="company_id.x_swd_licenses", readonly=False)
    x_swd_signer_name = fields.Char(related="company_id.x_swd_signer_name", readonly=False)
    x_swd_estimate_email = fields.Char(related="company_id.x_swd_estimate_email", readonly=False)
    x_swd_accent_color = fields.Char(related="company_id.x_swd_accent_color", readonly=False)
    x_swd_default_markup = fields.Float(related="company_id.x_swd_default_markup", readonly=False)
    x_swd_markup_cap = fields.Float(related="company_id.x_swd_markup_cap", readonly=False)
    x_swd_bank_name = fields.Char(related="company_id.x_swd_bank_name", readonly=False)
    x_swd_bank_routing = fields.Char(groups="swd_base.group_swd_accounting", related="company_id.x_swd_bank_routing", readonly=False)
    x_swd_bank_account = fields.Char(groups="swd_base.group_swd_accounting", related="company_id.x_swd_bank_account", readonly=False)
    x_swd_fraud_phone = fields.Char(related="company_id.x_swd_fraud_phone", readonly=False)
