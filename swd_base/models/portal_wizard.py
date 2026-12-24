from odoo import models

EMAIL_LAYOUT = "swd_base.mail_layout"


class PortalWizardUser(models.TransientModel):
    _inherit = "portal.wizard.user"

    def _send_email(self):
        """La invitación de un cliente de obra lleva nuestra imagen; las demás siguen siendo las de Odoo."""
        self.ensure_one()
        if not self.env.context.get("swd_invite"):
            return super()._send_email()
        user = self.user_id.sudo()
        user.partner_id.signup_prepare()
        self.env.ref("swd_base.mail_template_portal_invite").sudo().with_context(lang=user.lang).send_mail(
            self.id, email_layout_xmlid=EMAIL_LAYOUT, force_send=True)
        return True
