from odoo import fields, models

from .swd_milestone import TRIGGER_TYPES


class SwdTermsTemplate(models.Model):
    _name = "swd.terms.template"
    _description = "Contract Terms Template"
    _rec_name = "x_name"
    _order = "x_sequence, id"

    x_name = fields.Char(string="Template", required=True, translate=True)
    x_sequence = fields.Integer(default=10, string="Sequence")
    active = fields.Boolean(default=True)
    x_scope_html = fields.Html(string="Scope of work", translate=True)
    x_exclusions_html = fields.Html(string="Exclusions", translate=True)
    x_warranty_html = fields.Html(string="Warranty", translate=True)
    x_terms_html = fields.Html(string="Terms & conditions", translate=True)
    x_milestone_ids = fields.One2many("swd.terms.template.milestone", "x_template_id", string="Payment schedule")
    x_schedule_label = fields.Char(compute="_compute_x_schedule_label", string="Schedule")

    def _compute_x_schedule_label(self):
        for template in self:
            parts = [f"{m.x_percent:g}" for m in template.x_milestone_ids.sorted("x_sequence")]
            template.x_schedule_label = " / ".join(parts)


class SwdTermsTemplateMilestone(models.Model):
    _name = "swd.terms.template.milestone"
    _description = "Template Payment Milestone"
    _order = "x_sequence, id"
    _rec_name = "x_name"

    x_template_id = fields.Many2one("swd.terms.template", required=True, ondelete="cascade", string="Template")
    x_sequence = fields.Integer(default=10, string="Sequence")
    x_name = fields.Char(string="Milestone", required=True, translate=True)
    x_percent = fields.Float(string="%", required=True)
    x_trigger_type = fields.Selection(TRIGGER_TYPES, string="Trigger", default="custom", required=True)
    x_trigger_note = fields.Char(string="Release condition", translate=True)
    x_due_days = fields.Integer(string="Due days")
    x_due_business_days = fields.Boolean(string="Business days")

    def _swd_milestone_vals(self):
        return [
            {
                "x_sequence": line.x_sequence,
                "x_name": line.x_name,
                "x_amount_type": "percent",
                "x_percent": line.x_percent,
                "x_trigger_type": line.x_trigger_type,
                "x_trigger_note": line.x_trigger_note,
                "x_due_days": line.x_due_days,
                "x_due_business_days": line.x_due_business_days,
            }
            for line in self
        ]
