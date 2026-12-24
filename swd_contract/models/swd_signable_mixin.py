import base64
import logging

from markupsafe import escape

from odoo import Command, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_round

EMAIL_LAYOUT = "swd_base.mail_layout"

_logger = logging.getLogger(__name__)


class SwdSignableMixin(models.AbstractModel):
    """Shared behavior of contracts and change orders.

    Both are agreements that are sent in identified versions, signed once, and
    carry their own payment schedule whose amounts must add up exactly.
    """

    _name = "swd.signable.mixin"
    _description = "Signable Agreement Mixin"

    x_signed_by_name = fields.Char(string="Signed by", readonly=True, copy=False)
    x_signed_partner_id = fields.Many2one("res.partner", string="Signer contact", readonly=True, copy=False)
    x_signature = fields.Image(string="Signature", readonly=True, copy=False, max_width=1024, max_height=1024)
    x_signed_date = fields.Datetime(string="Signed on", readonly=True, copy=False)
    x_signed_ip = fields.Char(string="Signature IP", readonly=True, copy=False)
    x_signed_channel = fields.Selection(
        [("portal", "Client portal"), ("paper", "Paper / scanned"), ("email", "Email confirmation"),
         ("verbal", "Verbal / phone")],
        string="Signature channel",
        readonly=True,
        copy=False,
    )
    # ------------------------------------------------------------------
    # Hooks implemented by concrete models
    # ------------------------------------------------------------------
    def _swd_state_label(self):
        """Nombre visible y traducido del estado, para tablas HTML propias."""
        return dict(self._fields["x_state"]._description_selection(self.env)).get(self.x_state, "")

    def _swd_schedule_base(self):
        raise NotImplementedError

    def _swd_schedule_milestones(self):
        raise NotImplementedError

    def _swd_report_xmlid(self):
        raise NotImplementedError

    def _swd_version_vals(self):
        raise NotImplementedError

    # ------------------------------------------------------------------
    # Contractor fee over visible lines
    # ------------------------------------------------------------------
    def _swd_fee(self, lines, percent):
        """Honorario sobre las líneas que lo llevan; lo que se cobra al costo (permisos) queda fuera."""
        base = sum(lines.filtered(lambda line: not line.x_no_fee).mapped("x_subtotal"))
        return self.x_currency_id.round(base * percent / 100.0) if self.x_currency_id else 0.0

    def _swd_fee_label(self, percent):
        return self.env._("Contractor overhead and profit (%s%%)", f"{percent:g}")

    def _swd_priced_rows(self):
        """Líneas aprobadas y honorario, como (texto, cantidad, precio), para detallarlas en la factura."""
        self.ensure_one()
        is_contract = self._name == "swd.contract"
        lines = self.x_line_ids.filtered("x_included") if is_contract else self.x_line_ids
        rows = [
            (line.x_name, line.x_quantity, line.x_price_unit) if not (is_contract and line.x_discount)
            else (line.x_name, 1.0, line.x_subtotal)
            for line in lines
        ]
        percent = self.x_fee_percent if is_contract else self.x_markup_percent
        if self.x_fee_amount and lines:
            rows.append((self._swd_fee_label(percent), 1.0, self.x_fee_amount))
        return rows

    def _swd_fee_row_html(self, percent, amount):
        if not amount:
            return ""
        return f"<tr><td>{escape(self._swd_fee_label(percent))}</td><td style='text-align:right'>{amount:,.2f}</td></tr>"

    # ------------------------------------------------------------------
    # Payment schedule
    # ------------------------------------------------------------------
    def _swd_distribute_schedule(self):
        """Assign amounts; the last percent milestone absorbs cent rounding so the sum is exact."""
        for record in self:
            base = record._swd_schedule_base()
            milestones = record._swd_schedule_milestones().sorted(lambda m: (m.x_sequence, m.id))
            amounts = record._swd_compute_amounts(base, milestones)
            for milestone, amount in zip(milestones, amounts):
                if float_compare(milestone.x_amount, amount, precision_digits=2):
                    milestone.with_context(swd_schedule_write=True).x_amount = amount

    @staticmethod
    def _swd_compute_amounts(base, milestones):
        amounts = []
        for milestone in milestones:
            if milestone.x_amount_type == "fixed":
                amounts.append(float_round(milestone.x_fixed_amount, 2))
            else:
                amounts.append(float_round(base * milestone.x_percent / 100.0, 2))
        percent_idx = [i for i, m in enumerate(milestones) if m.x_amount_type == "percent"]
        difference = float_round(base - sum(amounts), 2)
        # Only cent-level rounding is absorbed; a real gap must surface in validation.
        if percent_idx and difference and abs(difference) <= 0.01 * len(amounts):
            last = percent_idx[-1]
            amounts[last] = float_round(amounts[last] + difference, 2)
        return amounts

    def _swd_check_schedule(self):
        """Schedules must match the agreed total to the cent before sending or signing."""
        for record in self:
            base = record._swd_schedule_base()
            milestones = record._swd_schedule_milestones()
            if float_compare(base, 0.0, precision_digits=2) <= 0:
                continue
            if not milestones:
                raise UserError(self.env._("%s has no payment schedule.", record.display_name))
            record._swd_distribute_schedule()
            total = sum(milestones.mapped("x_amount"))
            if float_compare(total, base, precision_digits=2):
                raise UserError(
                    self.env._(
                        "The payment schedule of %(doc)s adds up to %(total).2f but the agreed amount is %(base).2f.",
                        doc=record.display_name,
                        total=total,
                        base=base,
                    )
                )

    # ------------------------------------------------------------------
    # Versions and signatures
    # ------------------------------------------------------------------
    def _swd_render_pdf(self):
        """PDF rendering needs wkhtmltopdf; a failure must not block the commercial flow."""
        self.ensure_one()
        if self.env.context.get("swd_skip_pdf"):
            # Bulk loads (test data, imports) run without an HTTP server: wkhtmltopdf would stall on assets.
            return False
        try:
            pdf, _fmt = self.env["ir.actions.report"]._render_qweb_pdf(self._swd_report_xmlid(), self.ids)
        except (UserError, OSError, ValueError) as error:
            _logger.warning("SWD: PDF not generated for %s: %s", self.display_name, error)
            return False
        return pdf

    def _swd_attach_pdf(self, label):
        self.ensure_one()
        pdf = self._swd_render_pdf()
        if not pdf:
            return self.env["ir.attachment"]
        return self.env["ir.attachment"].create(
            {
                "name": f"{label}.pdf",
                "type": "binary",
                "datas": base64.b64encode(pdf),
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/pdf",
            }
        )

    # ------------------------------------------------------------------
    # Client emails
    # ------------------------------------------------------------------
    def _swd_email_template(self):
        return self.env.ref(f"swd_contract.mail_template_{self._name.replace('.', '_')}")

    def _swd_email_attachment(self):
        """El correo lleva el mismo PDF de la versión enviada, nunca uno distinto del que se firma."""
        self.ensure_one()
        version = self.env["swd.document.version"].sudo().search(
            self._swd_version_domain(), order="x_version desc", limit=1
        )
        return version.x_attachment_id

    def _swd_email_client(self):
        """Correo automático, solo a los contactos que lo pidieron."""
        self.ensure_one()
        if self.env.context.get("swd_no_email"):
            return
        partners, attachment = self.x_project_id._swd_email_partners(), self._swd_email_attachment()
        accesses = self.x_project_id.x_portal_access_ids
        newcomers = accesses._swd_without_user(partners).x_partner_id
        accesses._swd_invite_missing(newcomers)
        for partner in partners:
            context = {"swd_lang": partner.lang, "swd_first_time": partner in newcomers}
            self._swd_email_template().sudo().with_context(**context).send_mail(
                self.id, email_layout_xmlid=EMAIL_LAYOUT,
                email_values={"recipient_ids": [Command.link(partner.id)], "attachment_ids": attachment.ids},
            )
        if partners:
            self.message_post(body=self.env._("Emailed to %s", ", ".join(partners.mapped("name"))))

    def action_email_client(self):
        self.ensure_one()
        return self.x_project_id._swd_compose_action(self, self._swd_email_template(), self._swd_email_attachment())

    def _swd_sign_token(self):
        """Identifica la versión enviada que el cliente tiene en pantalla.

        Si la oficina reenvía el documento mientras el cliente lo lee, el token cambia
        y la firma se rechaza: nadie firma una versión que no vio.
        """
        self.ensure_one()
        version = self.env["swd.document.version"].sudo().search(
            self._swd_version_domain() + [("x_state", "=", "sent")], order="x_version desc", limit=1
        )
        return f"{self.id}-{version.id or 0}-{version.x_version or 0}"

    def _swd_snapshot_version(self, state):
        """Freeze what was sent so a later edit never changes what the client saw."""
        self.ensure_one()
        # Las versiones son evidencia: solo el código las crea o cambia de estado.
        versions = self.env["swd.document.version"].sudo().search(self._swd_version_domain())
        number = (max(versions.mapped("x_version")) if versions else 0) + 1
        versions.filtered(lambda v: v.x_state == "sent").write({"x_state": "superseded"})
        vals = self._swd_version_vals()
        label = f"{self.display_name} v{number}"
        attachment = self._swd_attach_pdf(label)
        vals.update(
            {
                "x_version": number,
                "x_state": state,
                "x_sent_date": fields.Datetime.now(),
                "x_attachment_id": attachment.id or False,
            }
        )
        return self.env["swd.document.version"].sudo().create(vals)

    def _swd_version_domain(self):
        raise NotImplementedError

    def _swd_store_signature(self, sign_data):
        """Persist signer evidence and mark the sent version as accepted.

        sign_data keys: name (required), signature (base64), ip, partner, channel, date.
        """
        self.ensure_one()
        vals = self._swd_signature_vals(sign_data)
        self.write(vals)
        version = self.env["swd.document.version"].sudo().search(
            self._swd_version_domain() + [("x_state", "=", "sent")], order="x_version desc", limit=1
        )
        version.write({
            "x_state": "accepted",
            "x_signed_by_name": vals["x_signed_by_name"],
            "x_signed_date": vals["x_signed_date"],
            "x_signed_ip": vals["x_signed_ip"],
            "x_signature": vals["x_signature"],
        })
        return version

    def _swd_signature_vals(self, sign_data):
        name = (sign_data.get("name") or "").strip()
        if not name:
            raise UserError(self.env._("The signer's full legal name is required."))
        partner = sign_data.get("partner")
        return {
            "x_signed_by_name": name,
            "x_signed_partner_id": partner.id if partner else False,
            "x_signature": sign_data.get("signature") or False,
            "x_signed_date": sign_data.get("date") or fields.Datetime.now(),
            "x_signed_ip": sign_data.get("ip") or False,
            "x_signed_channel": sign_data.get("channel") or "portal",
        }
