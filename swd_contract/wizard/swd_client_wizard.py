from odoo import fields, models


class SwdClientWizard(models.TransientModel):
    """Alta corta de cliente: solo lo que la oficina necesita para empezar un expediente."""

    _name = "swd.client.wizard"
    _description = "New Client"

    x_name = fields.Char(string="Legal entity or owner name", required=True)
    x_is_company = fields.Boolean(string="It is a company (LLC, Corp.)")
    x_contact_name = fields.Char(string="Main contact")
    x_phone = fields.Char(string="Phone")
    x_email = fields.Char(string="Email (portal access)")
    x_email_docs = fields.Boolean(string="Wants documents by email")
    x_lang = fields.Selection(
        selection=lambda self: self.env["res.lang"].get_installed(), string="Portal language", required=True,
        default=lambda self: self.env.company.partner_id.lang or self.env.lang,
    )

    def _swd_create_client(self):
        self.ensure_one()
        reach = {"phone": self.x_phone, "email": self.x_email, "lang": self.x_lang,
                 "x_swd_email_docs": self.x_email_docs}
        client = self.env["res.partner"].create(
            {"name": self.x_name, "is_company": self.x_is_company, "x_swd_role": "client", **reach}
        )
        if self.x_is_company and self.x_contact_name:
            # El contacto es la persona que entra al portal y firma; la empresa es el cliente legal.
            self.env["res.partner"].create(
                {"name": self.x_contact_name, "parent_id": client.id, "x_swd_role": "representative", **reach}
            )
        return client

    def action_save(self):
        self._swd_create_client()
        return {"type": "ir.actions.act_window_close"}

    def action_save_and_project(self):
        client = self._swd_create_client()
        action = self.env["ir.actions.act_window"]._for_xml_id("swd_contract.action_swd_project_wizard")
        action["context"] = {"default_x_partner_id": client.id}
        return action
