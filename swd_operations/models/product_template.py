from odoo import fields, models


class ProductTemplate(models.Model):
    """Catálogo de sistemas: se carga una vez y rellena las aperturas de cada proyecto nuevo."""

    _inherit = "product.template"

    x_is_swd_system = fields.Boolean(string="Window / door system", index=True)
    x_swd_configurations = fields.Char(string="Configurations", help="XO / OX / XX, single leaf…")
    x_swd_approval_ref = fields.Char(string="NOA / FL approval")
    x_swd_manufacturer_id = fields.Many2one("res.partner", string="Manufacturer / supplier")
