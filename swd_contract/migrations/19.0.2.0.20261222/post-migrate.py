"""Los estimados ya cargados pasan al nuevo módulo de Estimados con su estado."""

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    orders = env["sale.order"].search([("x_project_id", "!=", False)])
    orders.write({"x_is_estimate": True})
    for order in orders.filtered(lambda o: not o.x_title):
        order.write({"x_title": order.x_project_id.name, "x_property_id": order.x_project_id.x_property_id.id})
