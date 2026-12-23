from markupsafe import Markup

from odoo import api, fields, models
from odoo.tools import email_normalize, plaintext2html

SERVICES = [
    ("windows", "Impact windows"),
    ("doors", "Impact doors"),
    ("both", "Windows and doors"),
    ("repair", "Door repair"),
    ("other", "Something else"),
]
MAX_PER_HOUR = 60


class SwdWebRequest(models.Model):
    """Persona que pide un estimado desde el sitio web. No es cliente hasta que la oficina lo decide."""

    _name = "swd.web.request"
    _description = "Website Request"
    _order = "create_date desc, id desc"
    _rec_name = "x_name"

    x_name = fields.Char(string="Full name", required=True)
    x_phone = fields.Char(string="Phone")
    x_email = fields.Char(string="Email", required=True)
    x_city = fields.Char(string="City or ZIP")
    x_service = fields.Selection(SERVICES, string="Service", required=True, default="both")
    x_message = fields.Text(string="Message")
    x_lang = fields.Char(string="Page language", readonly=True)
    x_state = fields.Selection(
        [("new", "To answer"), ("contacted", "Contacted"), ("converted", "Estimate started"), ("discarded", "Discarded")],
        string="Status", default="new", required=True, readonly=True, index=True, copy=False)
    x_partner_id = fields.Many2one("res.partner", string="Client", readonly=True, copy=False)
    x_company_id = fields.Many2one("res.company", string="Company", required=True, default=lambda self: self.env.company)

    @api.model
    def _swd_limit_reached(self):
        """Tope por hora: un robot no puede llenar la base ni el correo de la oficina."""
        since = fields.Datetime.subtract(fields.Datetime.now(), hours=1)
        return self.sudo().search_count([("create_date", ">=", since)], limit=MAX_PER_HOUR) >= MAX_PER_HOUR

    @api.model
    def _swd_create_from_web(self, values, company):
        # El aviso va en el idioma de la oficina, no en el de quien escribe.
        office = self.sudo().with_context(lang=company.sudo().partner_id.lang or "en_US")
        request = office.create({**values, "x_company_id": company.id})
        request._swd_notify_office()
        return request

    def _swd_notify_office(self):
        """Avisa a la empresa; al contestar ese correo se le escribe a la persona."""
        company = self.x_company_id
        address = company.x_swd_estimate_email or company.email
        if not address:
            return
        service = dict(self._fields["x_service"]._description_selection(self.env))[self.x_service]
        rows = [(self.env._("Name"), self.x_name), (self.env._("Phone"), self.x_phone), (self.env._("Email"), self.x_email),
                (self.env._("City or ZIP"), self.x_city), (self.env._("Service"), service)]
        body = Markup().join(Markup("<p><b>%s:</b> %s</p>") % row for row in rows if row[1])
        self.env["mail.mail"].sudo().create({
            "subject": self.env._("Website request: %s", self.x_name), "email_from": company.email or address,
            "email_to": address, "reply_to": self.x_email, "body_html": body + plaintext2html(self.x_message or ""),
        })

    def action_contacted(self):
        self.write({"x_state": "contacted"})

    def action_discard(self):
        self.write({"x_state": "discarded"})

    def _swd_find_or_create_client(self):
        """Quien ya es cliente no se duplica: se reconoce por el correo."""
        partners = self.env["res.partner"]
        client = partners.search([("email_normalized", "=", email_normalize(self.x_email) or self.x_email)], limit=1)
        return client.commercial_partner_id or partners.create({
            "name": self.x_name, "email": self.x_email, "phone": self.x_phone, "city": self.x_city,
            "lang": self.x_lang or "en_US", "x_swd_role": "client",
        })

    def action_start_estimate(self):
        self.ensure_one()
        client = self.x_partner_id or self._swd_find_or_create_client()
        self.write({"x_partner_id": client.id, "x_state": "converted"})
        action = self.env["project.project"].swd_quick_action("estimate")
        action["context"] = {**action["context"], "default_partner_id": client.id}
        return action
