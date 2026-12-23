from odoo import fields, models
from odoo.exceptions import UserError


class SwdSignWizard(models.TransientModel):
    """Record a signature obtained outside the portal (paper or email), with evidence."""

    _name = "swd.sign.wizard"
    _description = "Record Signature"

    x_res_model = fields.Char(required=True, string="Document model")
    x_res_id = fields.Integer(required=True, string="Document ID")
    x_signer_name = fields.Char(string="Signer full name", required=True)
    x_signer_partner_id = fields.Many2one("res.partner", string="Signer contact")
    x_channel = fields.Selection(
        [("paper", "Paper / scanned"), ("email", "Email confirmation")], default="paper", required=True,
        string="Channel",
    )
    x_signature = fields.Binary(string="Signature image")
    x_evidence = fields.Binary(string="Signed document", required=True)
    x_evidence_name = fields.Char(string="Evidence file name")

    def action_confirm(self):
        self.ensure_one()
        if self.x_res_model not in ("swd.contract", "swd.change.order"):
            raise UserError(self.env._("Unsupported document."))
        record = self.env[self.x_res_model].browse(self.x_res_id).exists()
        if not record:
            raise UserError(self.env._("The document no longer exists."))
        return self._swd_sign_with_evidence(record)

    def _swd_sign_with_evidence(self, record):
        attachment = self.env["ir.attachment"].create({
            "name": self.x_evidence_name or "signed-document.pdf",
            "datas": self.x_evidence,
            "res_model": record._name,
            "res_id": record.id,
        })
        record._swd_sign({
            "name": self.x_signer_name,
            "signature": self.x_signature,
            "partner": self.x_signer_partner_id,
            "channel": self.x_channel,
        })
        record.x_sign_evidence_ids = [fields.Command.link(attachment.id)]
        return {"type": "ir.actions.act_window_close"}
