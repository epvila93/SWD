from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.swd_base.models.project_project import PROJECT_TYPES
from odoo.addons.swd_base.models.swd_property import PROPERTY_TYPES


class SwdProjectWizard(models.TransientModel):
    """Un solo diálogo crea la propiedad, el expediente y el contrato en borrador con su calendario."""

    _name = "swd.project.wizard"
    _description = "New Project"

    x_partner_id = fields.Many2one("res.partner", string="Client", required=True)
    x_name = fields.Char(string="Project name", required=True)
    x_project_type = fields.Selection(PROJECT_TYPES, string="Work type", default="supply_install", required=True)
    x_property_id = fields.Many2one(
        "swd.property", string="Existing property", domain="[('x_partner_id', '=', x_partner_id)]"
    )
    x_has_properties = fields.Boolean(compute="_compute_x_has_properties")
    x_property_type = fields.Selection(PROPERTY_TYPES, string="Property type", default="house")
    x_street = fields.Char(string="Street")
    x_unit = fields.Char(string="Unit")
    x_city = fields.Char(string="City")
    x_state_id = fields.Many2one(
        "res.country.state", string="State", domain="[('country_id.code', '=', 'US')]",
        default=lambda self: self.env.ref("base.state_us_10", raise_if_not_found=False),
    )
    x_zip = fields.Char(string="ZIP")
    x_permit_authority = fields.Char(string="Permit authority")
    x_target_date = fields.Date(string="Completion target")
    x_currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id)
    x_amount = fields.Monetary(string="Contract sum", currency_field="x_currency_id")
    x_business_days = fields.Integer(string="Business days")
    x_template_id = fields.Many2one("swd.terms.template", string="Payment schedule and terms")
    x_portal_access = fields.Boolean(string="Client can see and sign on the portal", default=True)

    @api.depends("x_partner_id")
    def _compute_x_has_properties(self):
        for wizard in self:
            wizard.x_has_properties = bool(wizard.x_partner_id.x_swd_property_ids)

    @api.onchange("x_partner_id")
    def _onchange_x_partner_id(self):
        if self.x_property_id.x_partner_id != self.x_partner_id:
            self.x_property_id = False

    def action_create_project(self):
        self.ensure_one()
        project = self._swd_create_project()
        if self.x_amount:
            self._swd_create_contract(project)
        if self.x_portal_access:
            self._swd_create_access(project)
        return project._swd_open_file()

    def _swd_get_property(self):
        if self.x_property_id:
            return self.x_property_id
        if not self.x_street:
            raise UserError(self.env._("Write the street or pick an existing property."))
        return self.env["swd.property"].create({
            "x_partner_id": self.x_partner_id.id, "x_property_type": self.x_property_type or "house",
            "x_street": self.x_street, "x_unit": self.x_unit, "x_city": self.x_city,
            "x_state_id": self.x_state_id.id, "x_zip": self.x_zip,
        })

    def _swd_create_project(self):
        return self.env["project.project"].create({
            "x_is_swd": True, "name": self.x_name, "partner_id": self.x_partner_id.id,
            "x_property_id": self._swd_get_property().id, "x_project_type": self.x_project_type,
            "x_permit_authority": self.x_permit_authority, "x_target_date": self.x_target_date,
        })

    def _swd_create_contract(self, project):
        """El contrato nace en borrador: nada compromete a la empresa hasta enviarlo y firmarlo."""
        days = self.env._("%s business days", self.x_business_days) if self.x_business_days else False
        contract = self.env["swd.contract"].create({
            "x_project_id": project.id, "x_title": self.x_name, "x_template_id": self.x_template_id.id,
            "x_target_date": self.x_target_date, "x_duration_text": days,
            "x_line_ids": [fields.Command.create({"x_name": self.x_name, "x_price_unit": self.x_amount})],
        })
        contract.action_apply_template()
        return contract

    def _swd_create_access(self, project):
        """Autoriza a la persona de contacto; la invitación se envía aparte, con su propio botón."""
        client = self.x_partner_id
        contact = client.child_ids.filtered("email")[:1] or client
        self.env["swd.portal.access"].create({
            "x_project_id": project.id, "x_partner_id": contact.id, "x_role": "owner", "x_can_sign": True,
        })
