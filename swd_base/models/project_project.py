from odoo import api, fields, models

PROJECT_TYPES = [
    ("supply_install", "Supply & install windows and doors"),
    ("install_only", "Installation only"),
    ("supply_only", "Supply only"),
    ("condo", "Condominium"),
    ("construction", "Construction / remodeling"),
    ("repair", "Repair / service"),
]

PHYSICAL_STATUS = [
    ("preparation", "Technical preparation"),
    ("not_started", "Not started"),
    ("in_progress", "In progress"),
    ("on_hold", "On hold"),
    ("substantially_complete", "Substantially complete"),
    ("completed", "Work completed"),
]

DOCUMENTARY_STATUS = [
    ("open", "Open"),
    ("pending_closeout", "Closeout documents pending"),
    ("complete", "Documentation complete"),
]


class ProjectProject(models.Model):
    _inherit = "project.project"

    x_is_swd = fields.Boolean(string="Project", default=False, index=True)
    x_code = fields.Char(string="File code", copy=False, readonly=True, index=True)
    x_short_name = fields.Char(string="Short name", help="Shown in the client portal navigation.")
    x_property_id = fields.Many2one("swd.property", string="Property", tracking=True, index=True)
    x_property_address = fields.Char(related="x_property_id.x_full_address", string="Address")
    x_project_type = fields.Selection(PROJECT_TYPES, string="Project type", default="supply_install")
    x_permit_authority = fields.Char(string="Permit authority")
    x_start_date = fields.Date(string="Construction start")
    x_target_date = fields.Date(string="Completion target")
    x_duration_text = fields.Char(string="Estimated duration", translate=True)
    x_physical_status = fields.Selection(
        PHYSICAL_STATUS, string="Work status", default="preparation", tracking=True, group_expand=True
    )
    x_documentary_status = fields.Selection(
        DOCUMENTARY_STATUS, string="Paperwork status", default="open", tracking=True
    )
    x_status_note = fields.Text(
        string="Status note for client",
        translate=True,
        help="Explains blockers (backorder, building review) without promising dates.",
    )

    _unique_x_code = models.Constraint("UNIQUE(x_code)", "The file code must be unique.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("x_is_swd") and not vals.get("x_code"):
                vals["x_code"] = self.env["ir.sequence"].next_by_code("swd.project.file") or "/"
        return super().create(vals_list)

    @api.depends("name", "x_code")
    def _compute_display_name(self):
        super()._compute_display_name()
        for project in self.filtered("x_code"):
            project.display_name = f"[{project.x_code}] {project.name}"

    @api.onchange("x_property_id")
    def _onchange_x_property_id(self):
        if self.x_property_id and not self.partner_id:
            self.partner_id = self.x_property_id.x_partner_id
