from odoo import api, models


class ProjectProject(models.Model):
    _inherit = "project.project"

    @api.model
    def _swd_dashboard_alerts(self):
        requests = self.env["swd.web.request"]
        found = requests.search([("x_state", "=", "new")]) if requests.has_access("read") else requests
        return {"web_requests": found, **super()._swd_dashboard_alerts()}

    def _swd_alert_labels(self):
        """Va primero: quien pide un estimado por la web suele escribir a varias empresas."""
        return {"web_requests": (self.env._("Website requests to answer"), "warning", None), **super()._swd_alert_labels()}
