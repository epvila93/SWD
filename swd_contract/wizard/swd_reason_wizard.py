from odoo import fields, models
from odoo.exceptions import UserError

ACTIONS = {
    "co_reject": ("swd.change.order", "_swd_reject"),
    "co_revision": ("swd.change.order", "_swd_request_revision"),
    "allocation_reverse": ("swd.payment.allocation", "_swd_reverse"),
    "milestone_exception": ("swd.milestone", "_swd_grant_exception"),
}


class SwdReasonWizard(models.TransientModel):
    """Every exception, rejection or reversal keeps who, when and why."""

    _name = "swd.reason.wizard"
    _description = "Reason"

    x_action = fields.Selection(
        selection=[
            ("co_reject", "Reject change order"),
            ("co_revision", "Request revision"),
            ("allocation_reverse", "Reverse allocation"),
            ("milestone_exception", "Authorize billing exception"),
        ],
        string="Action",
        required=True,
    )
    x_res_model = fields.Char(required=True, string="Document model")
    x_res_ids = fields.Char(required=True, string="Document IDs")
    x_reason = fields.Text(string="Reason", required=True)

    def action_confirm(self):
        self.ensure_one()
        model, method = ACTIONS[self.x_action]
        if model != self.x_res_model:
            raise UserError(self.env._("Inconsistent request."))
        ids = [int(i) for i in self.x_res_ids.split(",") if i]
        records = self.env[model].browse(ids).exists()
        if model == "swd.change.order":
            for record in records:
                getattr(record, method)(self.x_reason)
        else:
            getattr(records, method)(self.x_reason)
        return {"type": "ir.actions.act_window_close"}
