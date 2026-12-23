from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _swd_after_convert(self, contract):
        """Las ventanas y puertas marcadas en el estimado pasan al proyecto; las medidas se toman después."""
        super()._swd_after_convert(contract)
        project = self.x_project_id
        known = set(project.x_opening_ids.mapped("x_code"))
        for line in self._swd_priced_lines().filtered("x_opening_ref"):
            if line.x_opening_ref in known:
                continue
            known.add(line.x_opening_ref)
            self.env["swd.opening"].create(line._swd_opening_vals(project, contract))


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _swd_opening_vals(self, project, contract):
        """Un producto del catálogo aporta su ficha técnica; una línea libre solo marca, texto y cantidad."""
        catalog = self.product_id if self.product_id.x_is_swd_system else self.env["product.product"]
        return {
            "x_code": self.x_opening_ref, "x_project_id": project.id, "x_contract_id": contract.id,
            "x_location": self.x_location or self.name.split("\n")[0], "x_quantity": max(int(self.product_uom_qty), 1),
            "x_opening_type": "door" if self.x_opening_ref[:1].upper() in ("D", "E") else "window",
            "x_product_id": catalog.id, "x_system": catalog.default_code or False,
            "x_manufacturer_id": catalog.x_swd_manufacturer_id.id, "x_approval_ref": catalog.x_swd_approval_ref,
            "x_unit_cost": catalog.standard_price, "x_unit_price": self.price_unit, "x_state": "to_measure",
        }
