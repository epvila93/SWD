from odoo import api, fields, models
from odoo.exceptions import UserError


class SwdDocumentVersion(models.Model):
    """Immutable copy of what was sent to (and possibly accepted by) the client."""

    _name = "swd.document.version"
    _description = "Agreement Version"
    _order = "x_sent_date desc, id desc"
    _rec_name = "x_display"

    x_contract_id = fields.Many2one("swd.contract", string="Contract", ondelete="cascade", index=True)
    x_change_order_id = fields.Many2one("swd.change.order", string="Change order", ondelete="cascade", index=True)
    x_project_id = fields.Many2one(
        "project.project", compute="_compute_x_project_id", store=True, string="Project"
    )
    x_version = fields.Integer(string="Version", readonly=True)
    x_state = fields.Selection(
        [("sent", "Sent"), ("accepted", "Accepted"), ("superseded", "Superseded"), ("rejected", "Rejected")],
        string="Status",
        readonly=True,
    )
    x_amount = fields.Float(string="Amount", readonly=True, digits=(16, 2))
    x_snapshot_html = fields.Html(string="Snapshot", readonly=True, sanitize=False)
    x_attachment_id = fields.Many2one("ir.attachment", string="PDF", readonly=True)
    x_sent_date = fields.Datetime(string="Sent on", readonly=True)
    x_signed_by_name = fields.Char(readonly=True, string="Signed by name")
    x_signed_date = fields.Datetime(readonly=True, string="Signed date")
    x_signed_ip = fields.Char(readonly=True, string="Signed ip")
    x_signature = fields.Image(readonly=True, max_width=1024, max_height=1024, string="Signature")
    x_display = fields.Char(compute="_compute_x_display", string="Display")

    @api.depends("x_contract_id", "x_change_order_id")
    def _compute_x_project_id(self):
        for version in self:
            version.x_project_id = (
                version.x_change_order_id.x_project_id or version.x_contract_id.x_project_id
            )

    def _compute_x_display(self):
        for version in self:
            doc = version.x_change_order_id or version.x_contract_id
            version.x_display = f"{doc.x_name} v{version.x_version}"

    @api.ondelete(at_uninstall=False)
    def _unlink_never_accepted(self):
        if any(v.x_state == "accepted" for v in self):
            raise UserError(self.env._("An accepted version is evidence and cannot be deleted."))
