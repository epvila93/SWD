import logging

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class SwdPortalAccess(models.Model):
    """Portal authorization is per project and per contact, never by email or name matching."""

    _name = "swd.portal.access"
    _description = "Client Portal Access"
    _inherit = ["mail.thread"]
    _order = "x_project_id, x_partner_id"
    _rec_name = "x_partner_id"

    x_project_id = fields.Many2one("project.project", string="Project", required=True, index=True,
                                   domain=[("x_is_swd", "=", True)], ondelete="cascade")
    x_partner_id = fields.Many2one("res.partner", string="Contact", required=True, index=True)
    x_role = fields.Selection(
        [("owner", "Owner"), ("representative", "Representative"), ("manager", "Building manager"), ("viewer", "Viewer")],
        default="owner", required=True, string="Role",
    )
    x_can_view_financials = fields.Boolean(string="Sees contracts & payments", default=True)
    x_can_sign = fields.Boolean(string="Authorized signer", default=False, tracking=True)
    x_email_docs = fields.Boolean(related="x_partner_id.x_swd_email_docs", readonly=False, string="Emails")
    x_active = fields.Boolean(string="Active", default=True, tracking=True)
    x_granted_by_id = fields.Many2one("res.users", string="Granted by", default=lambda self: self.env.user, readonly=True)
    x_revoked_date = fields.Datetime(string="Revoked on", readonly=True)
    x_user_id = fields.Many2one("res.users", compute="_compute_x_user_id", string="Portal user")

    _unique_access = models.Constraint(
        "UNIQUE(x_project_id, x_partner_id)", "This contact already has access to the project."
    )

    @api.depends("x_partner_id")
    def _compute_x_user_id(self):
        for access in self:
            access.x_user_id = access.x_partner_id.with_context(active_test=False).user_ids[:1]

    def _swd_without_user(self, partners):
        """Accesos vigentes de estos contactos que todavía no tienen usuario para entrar."""
        return self.filtered(lambda a: a.x_active and a.x_partner_id in partners and not a.x_user_id)

    def _swd_invite_missing(self, partners):
        """Un correo con enlace al portal no sirve si la persona no puede entrar: se crea su acceso primero.

        Solo para contactos que la oficina ya autorizó en el proyecto. Si el correo pertenece a otro
        usuario no se puede invitar; se avisa en el registro y el documento sale igual.
        """
        for access in self._swd_without_user(partners):
            try:
                with self.env.cr.savepoint():
                    access.sudo().action_invite()
            except UserError as error:
                _logger.info("SWD: portal invitation skipped for access %s: %s", access.id, error)

    def action_revoke(self):
        self.write({"x_active": False, "x_revoked_date": fields.Datetime.now()})

    def action_restore(self):
        self.write({"x_active": True, "x_revoked_date": False})

    def action_invite(self):
        """Create (or reuse) the portal user and send the standard invitation."""
        for access in self:
            partner = access.x_partner_id
            if not partner.email:
                raise UserError(self.env._("%s needs an email to receive the portal invitation.", partner.name))
            wizard = self.env["portal.wizard"].with_context(active_ids=partner.ids, swd_invite=True).create({})
            wizard.user_ids.filtered(lambda u: u.partner_id == partner).action_grant_access()


class ProjectProject(models.Model):
    _inherit = "project.project"

    x_portal_access_ids = fields.One2many("swd.portal.access", "x_project_id", string="Portal access")
