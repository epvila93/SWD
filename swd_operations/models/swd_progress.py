from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command


class SwdTradeProgress(models.Model):
    """Physical progress per trade. Never derived from money paid."""

    _name = "swd.trade.progress"
    _description = "Progress by Trade"
    _inherit = ["mail.thread"]
    _order = "x_project_id, x_sequence, id"
    _rec_name = "x_name"

    x_project_id = fields.Many2one("project.project", string="Project", required=True, index=True,
                                   domain=[("x_is_swd", "=", True)])
    x_contract_id = fields.Many2one("swd.contract", string="Contract", domain="[('x_project_id', '=', x_project_id)]")
    x_sequence = fields.Integer(default=10, string="Sequence")
    x_name = fields.Char(string="Trade / stage", required=True, translate=True)
    x_weight = fields.Float(string="Weight", help="Agreed weight for the consolidated progress. Leave 0 to exclude.")
    x_progress = fields.Float(string="Progress %", tracking=True)
    x_status = fields.Selection(
        [("not_started", "Not started"), ("in_progress", "In progress"), ("on_hold", "On hold"), ("done", "Done")],
        default="not_started", string="Status", tracking=True,
    )
    x_note = fields.Text(string="Note for client", translate=True)
    x_portal_visible = fields.Boolean(string="Show on portal", default=True)


    @api.constrains("x_progress")
    def _check_x_progress_range(self):
        if any(not 0.0 <= trade.x_progress <= 100.0 for trade in self):
            raise ValidationError(self.env._("Progress must be between 0 and 100%."))

class SwdProjectUpdate(models.Model):
    """Timeline entries are published deliberately; internal notes never leak automatically."""

    _name = "swd.project.update"
    _description = "Project Update (timeline)"
    _order = "x_date desc, id desc"
    _rec_name = "x_title"

    x_project_id = fields.Many2one("project.project", string="Project", required=True, index=True,
                                   domain=[("x_is_swd", "=", True)])
    x_date = fields.Date(string="Date", required=True, default=fields.Date.context_today)
    x_title = fields.Char(string="Title", required=True, translate=True)
    x_body = fields.Text(string="Details", translate=True)
    x_kind = fields.Selection(
        [("milestone", "Milestone"), ("delivery", "Delivery"), ("payment", "Payment"), ("change", "Change order"),
         ("inspection", "Inspection"), ("blocker", "Blocker / delay"), ("photo", "Photos"), ("note", "Note")],
        default="note", string="Type",
    )
    x_photo_ids = fields.Many2many(
        "ir.attachment", "swd_project_update_photo_rel", "update_id", "attachment_id", string="Photos"
    )
    x_cover = fields.Binary(compute="_compute_x_cover", string="Cover photo")
    x_published = fields.Boolean(string="Published to client")
    x_published_date = fields.Datetime(string="Published on", readonly=True)
    x_author_id = fields.Many2one("res.users", string="Author", default=lambda self: self.env.user)

    @api.depends("x_photo_ids")
    def _compute_x_cover(self):
        """Primera foto, para reconocer el avance de un vistazo en las tarjetas."""
        for update in self:
            photos = update.sudo().x_photo_ids.filtered(lambda a: (a.mimetype or "").startswith("image/"))
            update.x_cover = photos[:1].datas

    def write(self, vals):
        if "x_published" in vals and not self.env.context.get("swd_publish"):
            # Publicar avisa al cliente y publica las fotos: solo por el botón del encargado de obra.
            raise UserError(self.env._("Use the Publish button to share an update with the client."))
        return super().write(vals)

    def _swd_require_site_manager(self):
        if not self.env.user.has_group("swd_base.group_swd_site_manager"):
            raise UserError(self.env._("Only a site manager publishes updates to the client."))

    def action_publish(self):
        self._swd_require_site_manager()
        for update in self.filtered(lambda u: not u.x_published):
            update.with_context(swd_publish=True).write({"x_published": True, "x_published_date": fields.Datetime.now()})
            update.x_photo_ids.write({"x_swd_published": True, "x_swd_project_id": update.x_project_id.id})
            update._swd_notify_client()

    def action_unpublish(self):
        self._swd_require_site_manager()
        self.with_context(swd_publish=True).write({"x_published": False})

    def _swd_notify_client(self):
        """Un aviso por publicación, con enlace: sin datos privados en el mensaje."""
        project = self.x_project_id
        partners = project._swd_email_partners(financial=False)
        template = self.env.ref("swd_operations.mail_template_progress").sudo()
        for partner in partners:
            template.with_context(swd_lang=partner.lang).send_mail(
                self.id, email_layout_xmlid="swd_base.mail_layout",
                email_values={"recipient_ids": [Command.link(partner.id)]},
            )
