from odoo import fields, models


class ProjectTask(models.Model):
    _inherit = "project.task"

    x_contract_id = fields.Many2one("swd.contract", string="Contract", domain="[('x_project_id', '=', project_id)]")
    x_change_order_id = fields.Many2one("swd.change.order", string="Change order", readonly=True)
    x_opening_ids = fields.Many2many("swd.opening", string="Openings")
    x_permit_id = fields.Many2one("swd.permit", string="Depends on permit",
                                  help="The task cannot start until this permit is approved.")
