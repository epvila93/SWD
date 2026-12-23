from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

UNIT_DAYS = {"day": 1.0, "half_day": 0.5, "hour": 1.0 / 8.0}


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    x_swd_day_rate = fields.Monetary(string="Current day rate", currency_field="x_swd_currency_id")
    x_swd_crew_role = fields.Selection(
        [("installer", "Installer"), ("helper", "Helper"), ("foreman", "Foreman"), ("other", "Other")],
        string="Crew role",
    )
    x_swd_currency_id = fields.Many2one(related="company_id.currency_id", string="Crew rate currency")


class SwdLaborLine(models.Model):
    """Rates are frozen per line: a future raise never rewrites past weeks."""

    _name = "swd.labor.line"
    _description = "Labor Line"
    _inherit = ["mail.thread"]
    _order = "x_date desc, x_employee_id"
    _rec_name = "x_display"

    x_date = fields.Date(string="Date", required=True, default=fields.Date.context_today)
    x_week = fields.Char(string="Week", compute="_compute_x_week", store=True)
    x_employee_id = fields.Many2one("hr.employee", string="Worker", required=True)
    x_project_id = fields.Many2one("project.project", string="Project", required=True, index=True,
                                   domain=[("x_is_swd", "=", True)])
    x_contract_id = fields.Many2one("swd.contract", string="Contract", domain="[('x_project_id', '=', x_project_id)]")
    x_task = fields.Char(string="Task")
    x_line_type = fields.Selection(
        [("work", "Work"), ("bonus", "Bonus"), ("reimbursement", "Reimbursement")],
        default="work", required=True, string="Type",
    )
    x_unit = fields.Selection(
        [("day", "Day"), ("half_day", "Half day"), ("hour", "Hour")], default="day", string="Unit"
    )
    x_quantity = fields.Float(string="Quantity", default=1.0)
    x_rate = fields.Monetary(string="Rate", currency_field="x_currency_id", aggregator=None)
    x_amount = fields.Monetary(string="Amount", compute="_compute_x_amount", store=True, readonly=False,
                               currency_field="x_currency_id")
    x_currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, string="Currency")
    x_overtime_verified = fields.Boolean(string="Extra hours verified")
    x_state = fields.Selection(
        [("draft", "Draft"), ("approved", "Approved"), ("paid", "Paid")], default="draft", tracking=True,
        string="Status",
    )
    x_display = fields.Char(compute="_compute_x_display", string="Display")

    @api.depends("x_date")
    def _compute_x_week(self):
        for line in self:
            if line.x_date:
                year, week, _day = line.x_date.isocalendar()
                line.x_week = f"{year}-W{week:02d}"
            else:
                line.x_week = False

    @api.depends("x_quantity", "x_rate", "x_line_type", "x_unit")
    def _compute_x_amount(self):
        for line in self:
            if line.x_line_type == "work":
                # Day rates apply per day: a half day is half the rate; hourly lines already carry an hourly rate.
                factor = 0.5 if line.x_unit == "half_day" else 1.0
                line.x_amount = line.x_quantity * line.x_rate * factor
            else:
                line.x_amount = line.x_amount or 0.0

    def _compute_x_display(self):
        for line in self:
            line.x_display = f"{line.x_employee_id.name} · {line.x_date}"

    @api.onchange("x_employee_id", "x_unit")
    def _onchange_x_rate(self):
        rate = self.x_employee_id.x_swd_day_rate
        self.x_rate = rate / 8.0 if self.x_unit == "hour" else rate

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("x_line_type", "work") == "work" and not vals.get("x_rate") and vals.get("x_employee_id"):
                employee = self.env["hr.employee"].browse(vals["x_employee_id"])
                rate = employee.x_swd_day_rate
                vals["x_rate"] = rate / 8.0 if vals.get("x_unit") == "hour" else rate
        return super().create(vals_list)

    @api.constrains("x_date", "x_employee_id", "x_quantity", "x_unit", "x_overtime_verified")
    def _check_x_one_day(self):
        """Two projects on the same day split one day; only verified extra hours exceed it."""
        for line in self.filtered(lambda l: l.x_line_type == "work"):
            same_day = self.search(
                [("x_employee_id", "=", line.x_employee_id.id), ("x_date", "=", line.x_date), ("x_line_type", "=", "work")]
            )
            days = sum(l.x_quantity * UNIT_DAYS.get(l.x_unit, 1.0) for l in same_day)
            if days > 1.0001 and not any(same_day.mapped("x_overtime_verified")):
                raise ValidationError(
                    self.env._("%(w)s already has %(d).2f days on %(date)s. Split the day or verify extra hours.",
                               w=line.x_employee_id.name, d=days, date=line.x_date)
                )

    def write(self, vals):
        if not self.env.context.get("swd_force_write"):
            if "x_state" in vals:
                raise UserError(self.env._("Labor lines are approved or paid only with their buttons."))
            if any(line.x_state != "draft" for line in self):
                # Lo aprobado alimenta costos y flujo de caja: se corrige con una línea nueva.
                raise UserError(self.env._("Approved or paid labor lines are frozen; add a correcting line."))
        return super().write(vals)

    def _swd_require_group(self, *xmlids):
        if not any(self.env.user.has_group(xmlid) for xmlid in xmlids):
            raise UserError(self.env._("You are not allowed to approve or pay labor."))

    def action_approve(self):
        self._swd_require_group("swd_base.group_swd_manager")
        self.filtered(lambda l: l.x_state == "draft").with_context(swd_force_write=True).write({"x_state": "approved"})

    def action_mark_paid(self):
        self._swd_require_group("swd_base.group_swd_manager", "swd_base.group_swd_accounting")
        self.filtered(lambda l: l.x_state == "approved").with_context(swd_force_write=True).write({"x_state": "paid"})
