from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _compute_access_url(self):
        """El enlace del correo lleva a la página propia y no al presupuesto genérico de Odoo."""
        super()._compute_access_url()
        for order in self.filtered("x_is_estimate"):
            order.access_url = f"/my/estimate/{order.id}"

    x_closed_token = fields.Char(string="Closed link", readonly=True, copy=False, groups="base.group_system")

    @api.depends("x_show_gallery")
    def _compute_x_gallery_url(self):
        for order in self:
            shown = order.x_is_estimate and order.x_show_gallery and self.env["swd.gallery.work"]._swd_published(order.company_id)
            order.x_gallery_url = order.get_portal_url(suffix="/gallery") if shown else False

    def _swd_close_link(self):
        """Con el acuerdo firmado, lo del cliente es privado: el enlace viejo ya no enseña el documento."""
        for order in self.filtered(lambda o: o.x_is_estimate and o.access_token):
            order.write({"x_closed_token": order.access_token, "access_token": False})

    def _swd_is_private(self):
        """Aunque alguien vuelva a generar un enlace, un acuerdo ya firmado no se abre sin usuario."""
        self.ensure_one()
        return self.x_contract_id.x_state in ("signed", "closed") or self.x_change_order_id.x_state == "approved"

    def _swd_client_can_answer(self):
        self.ensure_one()
        return self.x_estimate_state == "sent" and not self.is_expired

    def _swd_client_approve(self, name):
        """El cliente acepta el precio; el contrato se firma después, al convertir el estimado."""
        self.ensure_one()
        self.write({"signed_by": name, "signed_on": fields.Datetime.now()})
        self.action_confirm()
        self.message_post(body=self.env._("Approved online by %s.", name))
