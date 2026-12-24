from odoo import api, fields, models
from odoo.exceptions import UserError

PERMIT_KINDS = [
    ("building", "Building permit"),
    ("hoa", "HOA / condo approval"),
    ("arc", "ARC / ARCOM approval"),
    ("engineering", "Engineering / sealed plans"),
    ("noa", "NOA / product approval"),
    ("pressure", "Pressure calculations"),
    ("contractor_package", "Contractor package"),
    ("inspection", "Inspection"),
    ("other", "Other"),
]
PERMIT_STATES = [
    ("draft", "To prepare"),
    ("submitted", "Submitted / scheduled"),
    ("corrections", "Corrections requested"),
    ("approved", "Approved / passed"),
    ("rejected", "Rejected"),
    ("expired", "Expired"),
]


class SwdPermit(models.Model):
    """Permisos, aprobaciones e inspecciones: el mismo trámite ante una autoridad, con un solo flujo.

    Cada respuesta y cambio de estado queda fechado en el historial del registro.
    """

    _name = "swd.permit"
    _description = "Permit / Approval / Submittal"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "x_project_id, x_request_date desc, id desc"
    _rec_name = "x_name"

    x_name = fields.Char(string="Requirement", required=True, translate=True)
    x_kind = fields.Selection(PERMIT_KINDS, string="Type", required=True, default="building")
    x_project_id = fields.Many2one("project.project", string="Project", required=True, index=True,
                                   domain=[("x_is_swd", "=", True)])
    x_contract_id = fields.Many2one("swd.contract", string="Contract", domain="[('x_project_id', '=', x_project_id)]")
    x_authority = fields.Char(string="Authority / association")
    x_contact_id = fields.Many2one("res.partner", string="Contact")
    x_permit_number = fields.Char(string="Permit / file no.")
    x_request_date = fields.Date(string="Requested on")
    x_deadline = fields.Date(string="Deadline / visit date")
    x_next_action = fields.Char(string="Next action")
    x_state = fields.Selection(PERMIT_STATES, string="Status", default="draft", tracking=True)
    x_approved_date = fields.Date(string="Approved on", tracking=True)
    x_response = fields.Text(string="Response / corrections", tracking=True)
    x_milestone_id = fields.Many2one(
        "swd.milestone", string="Blocks milestone", domain="[('x_project_id', '=', x_project_id)]",
        help="The milestone stays blocked until this is approved.",
    )
    x_evidence_ids = fields.Many2many(
        "ir.attachment", "swd_permit_evidence_rel", "permit_id", "attachment_id", string="Approval evidence"
    )
    x_currency_id = fields.Many2one(related="x_project_id.x_currency_id")
    x_fee_paid = fields.Monetary(string="Fee paid to authority", currency_field="x_currency_id",
                                 help="Real cost. Billing it to the client is a separate contract concept.")
    x_portal_visible = fields.Boolean(string="Show progress on portal", default=True)
    x_opening_ids = fields.Many2many("swd.opening", string="Affected openings")

    def action_submit(self):
        self.write({"x_state": "submitted", "x_request_date": fields.Date.context_today(self)})

    def action_corrections(self):
        self.write({"x_state": "corrections"})
        for permit in self:
            permit.activity_schedule(
                "mail.mail_activity_data_todo", user_id=(permit.x_project_id.user_id or self.env.user).id,
                summary=self.env._("Corrections requested: %s", permit.x_name),
            )

    def action_approve(self):
        """Submitted is not approved: approval needs evidence."""
        for permit in self:
            if not permit.x_evidence_ids:
                raise UserError(self.env._("Attach the approval evidence before marking %s approved.", permit.x_name))
        self.write({"x_state": "approved", "x_approved_date": fields.Date.context_today(self)})

    def action_reject(self):
        self.write({"x_state": "rejected"})


class SwdPunchItem(models.Model):
    _name = "swd.punch.item"
    _description = "Punch List Item"
    _inherit = ["mail.thread"]
    _order = "x_project_id, x_priority desc, x_deadline, id"
    _rec_name = "x_description"

    x_project_id = fields.Many2one("project.project", string="Project", required=True, index=True,
                                   domain=[("x_is_swd", "=", True)])
    x_contract_id = fields.Many2one("swd.contract", string="Contract", domain="[('x_project_id', '=', x_project_id)]")
    x_location = fields.Char(string="Location")
    x_description = fields.Char(string="Item", required=True, translate=True)
    x_responsible_id = fields.Many2one("res.users", string="Responsible")
    x_priority = fields.Selection([("0", "Normal"), ("1", "High"), ("2", "Urgent")], default="0", string="Priority")
    x_deadline = fields.Date(string="Deadline")
    x_state = fields.Selection(
        [("open", "Open"), ("in_progress", "In progress"), ("done", "Done"), ("accepted", "Accepted by client")],
        default="open", string="Status", tracking=True, group_expand=True,
    )
    x_blocking_milestone_id = fields.Many2one(
        "swd.milestone", string="Blocks milestone", domain="[('x_project_id', '=', x_project_id)]",
        help="An open item can block one specific milestone without blocking other collections.",
    )
    x_photo_ids = fields.Many2many(
        "ir.attachment", "swd_punch_item_photo_rel", "punch_id", "attachment_id", string="Photos"
    )
    x_portal_visible = fields.Boolean(string="Show on portal", default=True)


class SwdMilestoneField(models.Model):
    """Field work can block a milestone: open punch items or a pending permit/inspection."""

    _inherit = "swd.milestone"

    x_blocking_punch_ids = fields.One2many("swd.punch.item", "x_blocking_milestone_id", string="Blocking punch items")
    x_blocking_permit_ids = fields.One2many("swd.permit", "x_milestone_id", string="Required approvals")

    @api.depends("x_blocking_punch_ids.x_state", "x_blocking_permit_ids.x_state")
    def _compute_x_state(self):
        return super()._compute_x_state()

    def _swd_is_blocked(self):
        open_items = self.x_blocking_punch_ids.filtered(lambda p: p.x_state in ("open", "in_progress"))
        pending = self.x_blocking_permit_ids.filtered(lambda p: p.x_state != "approved")
        return super()._swd_is_blocked() or bool(open_items) or bool(pending)
