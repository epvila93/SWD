from odoo import models


class SwdContract(models.Model):
    _inherit = "swd.contract"

    def _swd_after_sign(self):
        """Firmado el contrato, el enlace abierto del estimado deja de servir."""
        result = super()._swd_after_sign()
        self.env["sale.order"].sudo().search([("x_contract_id", "in", self.ids)])._swd_close_link()
        return result


class SwdChangeOrder(models.Model):
    _inherit = "swd.change.order"

    def _swd_after_approve(self):
        result = super()._swd_after_approve()
        self.env["sale.order"].sudo().search([("x_change_order_id", "in", self.ids)])._swd_close_link()
        return result
