from odoo import models


class MailComposeMessage(models.TransientModel):
    _inherit = "mail.compose.message"

    def _action_send_mail(self, auto_commit=False):
        """Al confirmar el envío, y no antes, se crea el acceso de quien todavía no puede entrar al portal."""
        project = self.env["project.project"].browse(self.env.context.get("swd_invite_project")).exists()
        if project:
            project.x_portal_access_ids._swd_invite_missing(self.partner_ids)
        result = super()._action_send_mail(auto_commit=auto_commit)
        if self.env.context.get("swd_invoice_sent"):
            self.env["account.move"].browse(self[:1]._evaluate_res_ids()).is_move_sent = True
        return result
