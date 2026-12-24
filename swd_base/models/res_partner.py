from odoo import api, fields, models

PARTNER_ROLES = [
    ("client", "Client"),
    ("representative", "Owner representative"),
    ("association", "Association / HOA"),
    ("engineer", "Engineer / architect"),
    ("inspector", "Inspector / authority"),
    ("supplier", "Supplier / manufacturer"),
    ("subcontractor", "Subcontractor"),
    ("contractor", "Licensed contractor"),
]


class ResPartner(models.Model):
    _inherit = "res.partner"

    x_swd_role = fields.Selection(PARTNER_ROLES, string="Construction role")
    x_swd_licenses = fields.Char(string="Contractor licenses")
    x_swd_email_docs = fields.Boolean(
        string="Wants documents by email",
        help="Contracts, change orders and project updates are also emailed. The client can change it on the portal.",
    )
    x_swd_property_ids = fields.One2many("swd.property", "x_partner_id", string="Owned properties")
    x_swd_property_count = fields.Integer(compute="_compute_x_swd_property_count", string="Property count")

    @api.depends("x_swd_property_ids")
    def _compute_x_swd_property_count(self):
        for partner in self:
            partner.x_swd_property_count = len(partner.x_swd_property_ids)

    def _swd_doc_lang(self):
        """Idioma del documento: el del cliente que lo recibe, aunque la oficina trabaje en otro.

        En el portal manda el idioma de quien lo descarga.
        """
        user = self.env.user
        viewer = user.lang if user.share and not user._is_public() else False
        return viewer or self[:1].lang or "en_US"

    def action_swd_open_properties(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Properties"),
            "res_model": "swd.property",
            "view_mode": "list,form",
            "domain": [("x_partner_id", "=", self.id)],
            "context": {"default_x_partner_id": self.id},
        }
