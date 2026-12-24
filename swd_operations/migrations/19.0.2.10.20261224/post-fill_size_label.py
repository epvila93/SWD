from odoo.api import Environment, SUPERUSER_ID


def migrate(cr, version):
    """Las aperturas guardadas con ancho y alto no tenían la medida escrita; se completa sin tocar las demás."""
    env = Environment(cr, SUPERUSER_ID, {})
    env["swd.opening"].search([("x_size_label", "in", (False, ""))])._compute_x_size_label()
