from odoo import api, fields, models


class SwdContract(models.Model):
    _inherit = "swd.contract"

    x_budget_cost = fields.Monetary(
        groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting",
        string="Initial cost budget", currency_field="x_currency_id",
        help="Baseline used for cost variance. Defaults to the internal cost of the scope lines at signing.",
    )
    x_estimate_to_complete = fields.Monetary(
        string="Estimated cost to complete (uncommitted)", currency_field="x_currency_id"
    )
    x_cost_actual = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Actual cost")
    x_cost_committed = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Open commitments")
    x_cost_final = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Estimated final cost")
    x_profit_projected = fields.Monetary(groups="swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Projected profit")
    x_margin_projected = fields.Float(groups="swd_base.group_swd_accounting", compute="_compute_x_profit", string="Projected margin %")
    x_cost_variance = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_profit", currency_field="x_currency_id", string="Cost variance")

    def _compute_x_profit(self):
        for contract in self:
            costs = contract.x_project_id._swd_cost_breakdown(contract)
            contract.x_cost_actual = costs["actual"]
            contract.x_cost_committed = costs["committed"]
            contract.x_cost_final = costs["actual"] + costs["committed"] + contract.x_estimate_to_complete
            contract.x_profit_projected = contract.x_current_value - contract.x_cost_final
            contract.x_margin_projected = (
                contract.x_profit_projected / contract.x_current_value * 100.0 if contract.x_current_value > 0 else 0.0
            )
            contract.x_cost_variance = contract.x_cost_final - contract.x_budget_cost

    def _swd_after_sign(self):
        super()._swd_after_sign()
        if not self.x_budget_cost:
            self.x_budget_cost = self.x_internal_cost


class SwdChangeOrder(models.Model):
    _inherit = "swd.change.order"

    x_task_ids = fields.One2many("project.task", "x_change_order_id", string="Tasks")

    def action_send(self):
        """Send for signature and publish the supporting photos to the client."""
        result = super().action_send()
        for order in self:
            order.x_photo_ids.write({"x_swd_published": True, "x_swd_project_id": order.x_project_id.id})
        return result

    def _swd_after_approve(self):
        """Approval creates the field task once; repeating approval is blocked upstream."""
        super()._swd_after_approve()
        if self.x_task_ids:
            return
        self.env["project.task"].create(
            {
                "name": f"{self.x_name} — {self.x_title}",
                "project_id": self.x_project_id.id,
                "x_contract_id": self.x_contract_id.id,
                "x_change_order_id": self.id,
                "description": self.x_reason,
            }
        )
