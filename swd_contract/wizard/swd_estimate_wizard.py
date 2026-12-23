from odoo import api, fields, models
from odoo.exceptions import UserError

MODES = [
    ("project", "A new project"),
    ("contract", "An additional contract in an existing project"),
    ("change_order", "A change order of a signed contract"),
]


class SwdEstimateWizard(models.TransientModel):
    """Convierte el estimado aprobado sin volver a escribir nada; reutiliza el alta de proyectos."""

    _name = "swd.estimate.wizard"
    _inherit = "swd.project.wizard"
    _description = "Convert Estimate"

    x_order_id = fields.Many2one("sale.order", string="Estimate", required=True, readonly=True, ondelete="cascade")
    x_mode = fields.Selection(MODES, string="It becomes", required=True, default="project")
    x_project_id = fields.Many2one(
        "project.project", string="Project", domain="[('x_is_swd', '=', True), ('partner_id', '=', x_partner_id)]"
    )
    x_contract_id = fields.Many2one(
        "swd.contract", string="Contract it changes",
        domain="[('x_project_id', '=', x_project_id), ('x_state', '=', 'signed')]",
    )
    x_total = fields.Monetary(related="x_order_id.amount_total", currency_field="x_currency_id", string="Approved total")

    @api.onchange("x_project_id")
    def _onchange_x_project_id(self):
        if self.x_contract_id.x_project_id != self.x_project_id:
            self.x_contract_id = self.x_project_id._swd_main_contract()

    def action_convert(self):
        self.ensure_one()
        order = self.x_order_id
        order._swd_check_not_converted()
        if order.x_estimate_state != "approved":
            raise UserError(self.env._("Approve the estimate before converting it."))
        project = self._swd_target_project()
        order.x_project_id = project
        record = self._swd_convert_change_order(project) if self.x_mode == "change_order" else self._swd_convert_contract(project)
        order.message_post(body=self.env._("Converted into %s.", record.display_name))
        order._swd_after_convert(record if record._name == "swd.contract" else record.x_contract_id)
        return project._swd_open_file() if self.x_mode == "project" else order.action_swd_open_target()

    def _swd_target_project(self):
        if self.x_mode == "project":
            project = self._swd_create_project()
            if self.x_portal_access:
                self._swd_create_access(project)
            return project
        if not self.x_project_id:
            raise UserError(self.env._("Choose the project that receives this work."))
        if self.x_project_id.partner_id.commercial_partner_id != self.x_order_id.partner_id.commercial_partner_id:
            raise UserError(self.env._("The project belongs to another client."))
        return self.x_project_id

    def _swd_convert_contract(self, project):
        order = self.x_order_id
        contract = self.env["swd.contract"].create(order._swd_contract_vals(project, self.x_template_id))
        contract.action_apply_template()
        notes = order._swd_notes_html()
        if notes:
            contract.x_scope_html = (contract.x_scope_html or "") + notes
        order._swd_check_converted_total(contract.x_proposed_amount)
        order.x_contract_id = contract
        return contract

    def _swd_convert_change_order(self, project):
        if not self.x_contract_id:
            raise UserError(self.env._("Choose the signed contract that changes."))
        order = self.x_order_id
        change = self.env["swd.change.order"].create(order._swd_change_order_vals(project, self.x_contract_id))
        milestones = [
            fields.Command.create(dict(vals, x_contract_id=self.x_contract_id.id))
            for vals in self.x_template_id.x_milestone_ids._swd_milestone_vals()
        ]
        change.write({"x_milestone_ids": milestones})
        order._swd_check_converted_total(change.x_amount)
        order.x_change_order_id = change
        return change
