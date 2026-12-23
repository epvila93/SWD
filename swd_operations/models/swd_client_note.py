from odoo import Command, api, fields, models
from odoo.exceptions import UserError

NOTE_KINDS = [
    ("project", "Project"),
    ("contract", "Contract"),
    ("change_order", "Change order"),
    ("opening", "Window / door"),
    ("invoice", "Invoice"),
]
NOTE_MODELS = {
    "project": "project.project", "contract": "swd.contract", "change_order": "swd.change.order",
    "opening": "swd.opening", "invoice": "account.move",
}
FINANCIAL_KINDS = ("contract", "change_order", "invoice")
CLIENT_FIELDS = {"x_project_id", "x_kind", "x_res_id", "x_subject", "x_partner_id", "x_body"}


class SwdClientNote(models.Model):
    """Nota que el cliente deja en el portal sobre algo concreto de su obra, con la respuesta de la oficina.

    Vive aparte del historial interno a propósito: el cliente solo lee sus notas y las respuestas
    escritas para él, nunca un mensaje interno o dirigido a un proveedor.
    """

    _name = "swd.client.note"
    _description = "Client Note"
    _order = "create_date desc, id desc"
    _rec_name = "x_subject"

    x_project_id = fields.Many2one("project.project", string="Project", required=True, index=True, readonly=True, ondelete="cascade")
    x_kind = fields.Selection(NOTE_KINDS, string="About", required=True, default="project", readonly=True)
    x_res_id = fields.Integer(string="Record", required=True, readonly=True)
    x_subject = fields.Char(string="Subject", required=True, readonly=True)
    x_partner_id = fields.Many2one("res.partner", string="Client", required=True, readonly=True)
    x_body = fields.Text(string="Note", required=True, readonly=True)
    x_reply = fields.Text(string="Reply to the client")
    x_reply_user_id = fields.Many2one("res.users", string="Answered by", readonly=True)
    x_reply_date = fields.Datetime(string="Answered on", readonly=True)
    x_state = fields.Selection([("open", "To answer"), ("read", "Read"), ("answered", "Answered")],
                               string="Status", default="open", required=True, readonly=True, index=True)

    def write(self, vals):
        # Lo que escribió el cliente es constancia: la oficina responde, no lo corrige.
        if CLIENT_FIELDS & set(vals):
            raise UserError(self.env._("A client note cannot be modified. Write a reply instead."))
        if "x_reply" in vals and any(note.x_state == "answered" for note in self):
            raise UserError(self.env._("This reply was already sent to the client."))
        return super().write(vals)

    @api.model
    def _swd_create_from_client(self, record, kind, partner, body, subject=False):
        """Guarda la nota y avisa a quienes siguen el proyecto. El permiso lo comprueba antes el portal."""
        project = record if kind == "project" else record.x_project_id
        note = self.create({
            "x_project_id": project.id, "x_kind": kind, "x_res_id": record.id, "x_partner_id": partner.id,
            "x_subject": subject or self._swd_subject(record, kind), "x_body": body,
        })
        # En el historial de la obra, que también lee el equipo de campo, no se copia lo que trata de dinero.
        text = self.env._("Client note: %s", note.x_subject)
        project.with_context(mail_create_nosubscribe=True).message_post(
            body=text if kind in FINANCIAL_KINDS else f"{text} — {body}", author_id=partner.id,
            message_type="comment", subtype_xmlid="mail.mt_comment",
        )
        return note

    @api.model
    def _swd_subject(self, record, kind):
        parts = {
            "contract": ("x_name", "x_title"), "change_order": ("x_name", "x_title"), "opening": ("x_code", "x_location"),
        }.get(kind, ("name",))
        return " — ".join(record[name] for name in parts if record[name])

    def action_reply(self):
        """Publica la respuesta en el portal y, si el cliente pidió correos, también se la envía."""
        for note in self:
            if note.x_state == "answered":
                raise UserError(self.env._("This reply was already sent to the client."))
            if not (note.x_reply or "").strip():
                raise UserError(self.env._("Write the reply before sending it."))
            note.write({"x_state": "answered", "x_reply_user_id": self.env.user.id, "x_reply_date": fields.Datetime.now()})
            note._swd_email_reply()

    def action_mark_read(self):
        self.filtered(lambda note: note.x_state == "open").write({"x_state": "read"})

    def _swd_email_reply(self):
        self.ensure_one()
        access = self.sudo().x_project_id.x_portal_access_ids.filtered(
            lambda a: a.x_active and a.x_partner_id == self.x_partner_id)
        if not access or not access.x_email_docs or not self.x_partner_id.email:
            return
        self.env.ref("swd_operations.mail_template_client_note").sudo().send_mail(
            self.id, email_layout_xmlid="mail.mail_notification_light",
            email_values={"recipient_ids": [Command.link(self.x_partner_id.id)]},
        )

    def action_open_record(self):
        """Abre aquello de lo que habla el cliente, con los permisos de quien lo pide."""
        self.ensure_one()
        if self.x_kind == "project":
            return self.x_project_id._swd_open_file()
        return {"type": "ir.actions.act_window", "res_model": NOTE_MODELS[self.x_kind], "res_id": self.x_res_id,
                "views": [(False, "form")], "target": "current"}
