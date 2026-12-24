from odoo import api, models


class AccountMove(models.Model):
    _inherit = "account.move"

    @api.depends("x_project_id")
    def _compute_access_url(self):
        """Los avisos de una factura de obra abren nuestro portal, no la página genérica de facturas."""
        super()._compute_access_url()
        for move in self.filtered(lambda m: m.x_project_id and m.move_type in ("out_invoice", "out_refund")):
            move.access_url = f"/my/swd/{move.x_project_id.id}/payments"
