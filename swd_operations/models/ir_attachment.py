from odoo import api, fields, models
from odoo.exceptions import AccessError

PUBLISHERS = ("swd_base.group_swd_site_manager", "swd_base.group_swd_sales", "swd_base.group_swd_accounting")

DOC_TYPES = [
    ("contract", "Contract / change order"),
    ("permit", "Permit / approval"),
    ("plan", "Plans / drawings"),
    ("inspection", "Inspection / certificate"),
    ("warranty", "Warranty / manual"),
    ("photo", "Progress photo"),
    ("quote", "Supplier quote (client copy)"),
    ("insurance", "Insurance / license"),
    ("invoice", "Invoice / receipt"),
    ("other", "Other"),
]


class IrAttachment(models.Model):
    """Published documents are an explicit list; everything else stays internal."""

    _inherit = "ir.attachment"

    x_swd_project_id = fields.Many2one("project.project", string="Project", index=True)
    x_swd_published = fields.Boolean(string="Published to client", index=True)
    x_swd_doc_type = fields.Selection(DOC_TYPES, string="Construction document type", default="other")
    x_swd_title = fields.Char(string="Client title", translate=True)
    x_swd_doc_date = fields.Date(string="Document date")

    @api.model_create_multi
    def create(self, vals_list):
        self._swd_check_publisher(vals_list)
        for vals in vals_list:
            if not vals.get("x_swd_project_id") and vals.get("res_model") == "project.project" and vals.get("res_id"):
                vals["x_swd_project_id"] = vals["res_id"]
        return super().create(vals_list)

    def write(self, vals):
        self._swd_check_publisher([vals])
        return super().write(vals)

    def _swd_check_publisher(self, vals_list):
        """Publicar expone el archivo al cliente: un instalador puede subir fotos, no decidir qué se muestra."""
        if self.env.su or not any(vals.get("x_swd_published") for vals in vals_list):
            return
        if not any(self.env.user.has_group(group) for group in PUBLISHERS):
            raise AccessError(self.env._("Only the office or a site manager can publish files to the client."))

    def action_swd_publish(self):
        self.write({"x_swd_published": True})

    def action_swd_unpublish(self):
        self.write({"x_swd_published": False})
