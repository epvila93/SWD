from odoo import api, fields, models

PROPERTY_TYPES = [
    ("house", "Single-family house"),
    ("condo", "Condominium unit"),
    ("townhouse", "Townhouse"),
    ("multifamily", "Multi-family / duplex"),
    ("commercial", "Commercial"),
    ("other", "Other"),
]


class SwdProperty(models.Model):
    _name = "swd.property"
    _description = "Property"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "x_name"
    _order = "x_name"

    x_name = fields.Char(string="Property", compute="_compute_x_name", store=True, readonly=False)
    active = fields.Boolean(default=True)
    x_partner_id = fields.Many2one("res.partner", string="Owner / legal client", required=True, tracking=True)
    x_property_type = fields.Selection(PROPERTY_TYPES, string="Type", default="house", required=True)
    x_street = fields.Char(string="Street", required=True)
    x_unit = fields.Char(string="Unit")
    x_city = fields.Char(string="City")
    x_state_id = fields.Many2one("res.country.state", string="State")
    x_zip = fields.Char(string="ZIP")
    x_country_id = fields.Many2one("res.country", string="Country", default=lambda self: self.env.ref("base.us"))
    x_association_id = fields.Many2one("res.partner", string="Association / HOA")
    x_building_manager_id = fields.Many2one("res.partner", string="Building manager")
    x_notes = fields.Html(string="Site notes", help="Access, schedules and building requirements.")
    x_project_ids = fields.One2many("project.project", "x_property_id", string="Projects")
    x_project_count = fields.Integer(compute="_compute_x_project_count", string="Project count")
    x_full_address = fields.Char(compute="_compute_x_full_address", string="Full address")
    x_company_id = fields.Many2one("res.company", string="Company", default=lambda self: self.env.company)

    @api.depends("x_street", "x_unit", "x_city")
    def _compute_x_name(self):
        for prop in self:
            parts = [prop.x_street or ""]
            if prop.x_unit:
                parts.append(prop.x_unit)
            if prop.x_city:
                parts.append(prop.x_city)
            prop.x_name = ", ".join(p for p in parts if p)

    @api.depends("x_street", "x_unit", "x_city", "x_state_id", "x_zip")
    def _compute_x_full_address(self):
        for prop in self:
            line = ", ".join(p for p in [prop.x_street, prop.x_unit, prop.x_city] if p)
            tail = " ".join(p for p in [prop.x_state_id.code or "", prop.x_zip or ""] if p)
            prop.x_full_address = f"{line}, {tail}" if tail else line

    @api.depends("x_project_ids")
    def _compute_x_project_count(self):
        for prop in self:
            prop.x_project_count = len(prop.x_project_ids)

    @api.model
    def name_create(self, name):
        """Escribir "12 Palm St, Jupiter, 33458" crea la propiedad sin abrir otra ficha."""
        parts = [part.strip() for part in name.split(",") if part.strip()]
        partner = self.env.context.get("default_x_partner_id")
        if not partner or not parts:
            return super().name_create(name)
        vals = {"x_street": parts[0], "x_partner_id": partner}
        if len(parts) > 1 and parts[-1].isdigit():
            vals["x_zip"] = parts.pop()
        if len(parts) > 1:
            vals["x_city"] = parts[-1]
        prop = self.create(vals)
        return prop.id, prop.display_name

    def action_open_projects(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Projects"),
            "res_model": "project.project",
            "view_mode": "list,form",
            "domain": [("x_property_id", "=", self.id)],
            "context": {"default_x_property_id": self.id, "default_partner_id": self.x_partner_id.id},
        }
