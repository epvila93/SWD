from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tools import float_compare

from .swd_contract_line import LINE_CATEGORIES
from .swd_signable_mixin import EMAIL_LAYOUT

# Unidad de Odoo → unidad del contrato, por xmlid: el nombre cambia con el idioma.
UOM_XMLIDS = {
    "uom.product_uom_unit": "ea",
    "uom.product_uom_hour": "hour",
    "uom.product_uom_day": "day",
    "uom.product_uom_square_foot": "sf",
    "uom.product_uom_foot": "lf",
    "swd_contract.product_uom_lump_sum": "ls",
}
ESTIMATE_STATES = [
    ("draft", "Draft"),
    ("sent", "Sent"),
    ("approved", "Approved"),
    ("converted", "Converted"),
    ("lost", "Not approved"),
]
FOLLOW_UP_DAYS = 3


class SaleOrder(models.Model):
    """El estimado vive solo: no todo estimado llega a ser trabajo. Al aprobarse se convierte una sola vez."""

    _inherit = "sale.order"

    x_is_estimate = fields.Boolean(string="Estimate", index=True)
    x_title = fields.Char(string="Work title", help="What is being estimated. It becomes the title of the project or contract.")
    x_property_id = fields.Many2one(
        "swd.property", string="Job address", domain="[('x_partner_id', '=', partner_id)]"
    )
    x_project_id = fields.Many2one(
        "project.project", string="Project", index=True, domain=[("x_is_swd", "=", True)], copy=False
    )
    x_contract_id = fields.Many2one("swd.contract", string="Contract", copy=False, readonly=True)
    x_change_order_id = fields.Many2one("swd.change.order", string="Change order", copy=False, readonly=True)
    x_template_id = fields.Many2one("swd.terms.template", string="Payment schedule")
    x_fee_percent = fields.Float(
        string="Contractor fee %", help="Cost plus: percentage added over the lines and shown to the client."
    )
    x_work_amount = fields.Monetary(compute="_compute_x_estimate_amounts", string="Work")
    x_fee_amount = fields.Monetary(compute="_compute_x_estimate_amounts", string="Contractor fee")
    x_estimate_total = fields.Monetary(compute="_compute_x_estimate_amounts", string="Estimate total")
    x_show_gallery = fields.Boolean(string="Show completed projects", default=True,
                                    help="The client sees the gallery of completed projects inside this estimate.")
    x_gallery_url = fields.Char(compute="_compute_x_gallery_url", string="Gallery link")
    x_estimate_state = fields.Selection(
        ESTIMATE_STATES, string="Estimate status", compute="_compute_x_estimate_state", store=True, index=True,
        group_expand=True,
    )

    @api.depends("state", "x_contract_id", "x_change_order_id")
    def _compute_x_estimate_state(self):
        for order in self:
            if order.x_contract_id or order.x_change_order_id:
                order.x_estimate_state = "converted"
            else:
                order.x_estimate_state = {"sale": "approved", "cancel": "lost"}.get(order.state, order.state)

    def _compute_x_gallery_url(self):
        """El portal lo extiende: sin galería publicada no hay enlace en el correo."""
        self.x_gallery_url = False

    @api.depends("order_line.price_subtotal", "order_line.x_no_fee", "order_line.price_tax", "x_fee_percent")
    def _compute_x_estimate_amounts(self):
        """Total en vivo mientras se escribe; la línea de honorario se guarda al grabar."""
        for order in self:
            work = order.order_line.filtered(lambda l: not l.display_type and not l.x_is_fee)
            order.x_work_amount = sum(work.mapped("price_subtotal"))
            order.x_fee_amount = order._swd_fee_value(work)
            order.x_estimate_total = order.x_work_amount + order.x_fee_amount + sum(work.mapped("price_tax"))

    def _swd_fee_value(self, work):
        base = sum(work.filtered(lambda l: not l.x_no_fee).mapped("price_subtotal"))
        amount = base * self.x_fee_percent / 100.0
        return self.currency_id.round(amount) if self.currency_id else amount

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            is_estimate = vals.get("x_is_estimate", self.env.context.get("default_x_is_estimate"))
            if is_estimate and vals.get("name", self.env._("New")) in (self.env._("New"), "New", False):
                vals["name"] = self.env["ir.sequence"].next_by_code("swd.estimate") or "New"
        orders = super().create(vals_list)
        orders._swd_sync_fee_line()
        return orders

    def write(self, vals):
        sent = self.filtered(lambda o: o.x_is_estimate and o.state == "draft") if vals.get("state") == "sent" else self.browse()
        result = super().write(vals)
        if {"order_line", "x_fee_percent"} & set(vals):
            self._swd_sync_fee_line()
        sent._swd_schedule_follow_up()
        return result

    def _swd_sync_fee_line(self):
        """El honorario es una línea más: así el PDF, el portal y el total del cliente siempre coinciden."""
        for order in self.filtered(lambda o: o.x_is_estimate and o.state in ("draft", "sent")):
            work = order.order_line.filtered(lambda l: not l.display_type and not l.x_is_fee)
            fee_line, amount = order.order_line.filtered("x_is_fee"), order._swd_fee_value(work)
            if not amount:
                fee_line.unlink()
                continue
            vals = {"name": order._swd_fee_line_name(), "price_unit": amount, "product_uom_qty": 1.0, "sequence": 9999}
            if fee_line:
                fee_line[:1].write(vals)
            else:
                vals.update({"order_id": order.id, "x_is_fee": True, "x_no_fee": True, "x_category": "other",
                             "product_id": self.env.ref("swd_contract.product_swd_fee").id})
                self.env["sale.order.line"].create(vals)

    def _swd_fee_line_name(self):
        lang = self.partner_id.lang or "en_US"
        return self.with_context(lang=lang).env._("Contractor overhead and profit (%s%%)", f"{self.x_fee_percent:g}")

    def _swd_schedule_follow_up(self):
        """Un estimado enviado sin respuesta se pierde: queda un recordatorio para llamar al cliente."""
        # Al reenviar se sustituye el recordatorio anterior; las llamadas que alguien programó a mano no se tocan.
        self.activity_unlink(["mail.mail_activity_data_call"])
        for order in self:
            order.activity_schedule(
                "mail.mail_activity_data_call", user_id=(order.user_id or self.env.user).id,
                date_deadline=fields.Date.add(fields.Date.context_today(order), days=FOLLOW_UP_DAYS),
                summary=self.env._("Follow up the estimate"),
            )

    @api.onchange("partner_id")
    def _onchange_partner_id_swd(self):
        if self.x_property_id.x_partner_id != self.partner_id:
            properties = self.partner_id.x_swd_property_ids
            self.x_property_id = properties if len(properties) == 1 else False

    @api.onchange("x_project_id")
    def _onchange_x_project_id(self):
        if self.x_project_id:
            self.partner_id = self.x_project_id.partner_id
            self.x_property_id = self.x_project_id.x_property_id

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_confirm(self):
        """Aprobar un estimado no despacha productos ni crea tareas: el trabajo empieza al convertirlo."""
        estimates = self.filtered("x_is_estimate")
        for order in estimates:
            if order.state not in ("draft", "sent"):
                raise UserError(self.env._("%s was already answered.", order.name))
            if not order.order_line.filtered(lambda l: not l.display_type):
                raise UserError(self.env._("The estimate has no priced lines."))
        estimates.write({"state": "sale"})
        for order in estimates:
            order.message_post(body=self.env._("Estimate approved. Next step: convert it."))
            order.activity_unlink(["mail.mail_activity_data_call"])
        others = self - estimates
        return super(SaleOrder, others).action_confirm() if others else True

    def action_swd_send(self):
        """Correo ya redactado con el PDF del estimado; al enviarlo queda como Enviado."""
        self.ensure_one()
        if not self.order_line.filtered(lambda l: not l.display_type):
            raise UserError(self.env._("The estimate has no priced lines."))
        template = self.env.ref("swd_contract.mail_template_estimate")
        return {
            "type": "ir.actions.act_window", "name": self.env._("Send estimate"), "res_model": "mail.compose.message",
            "views": [(False, "form")], "target": "new",
            "context": {
                "default_model": self._name, "default_res_ids": self.ids, "default_template_id": template.id,
                "default_composition_mode": "comment", "default_email_layout_xmlid": EMAIL_LAYOUT,
                "mark_so_as_sent": True, "swd_lang": self.partner_id.lang,
            },
        }

    def _message_post_after_hook(self, message, msg_vals):
        """Si el enlace ya salió hacia el cliente, el estimado está enviado: también con "enviar más tarde"."""
        for order in self.filtered(lambda o: o.x_is_estimate and o.state == "draft"):
            if f"/my/estimate/{order.id}?" in (message.body or ""):
                order.state = "sent"
        return super()._message_post_after_hook(message, msg_vals)

    def action_swd_mark_sent(self):
        self.filtered(lambda o: o.state == "draft").write({"state": "sent"})

    def action_swd_lost(self):
        """Se conserva para consulta; se puede reabrir si el cliente vuelve."""
        self._swd_check_not_converted()
        self.activity_unlink(["mail.mail_activity_data_call"])
        self.write({"state": "cancel"})

    def action_swd_reopen(self):
        """Vuelve a borrador para cambiar precios; un estimado convertido ya no se toca."""
        self._swd_check_not_converted()
        self.write({"state": "draft", "signature": False, "signed_by": False, "signed_on": False})

    def _swd_check_not_converted(self):
        if any(order.x_estimate_state == "converted" for order in self):
            raise UserError(self.env._("This estimate was already converted; changes go through a change order."))

    def action_swd_convert(self):
        """Abre el diálogo ya lleno: solo se elige a dónde va el trabajo."""
        self.ensure_one()
        if self.x_estimate_state == "converted":
            return self.action_swd_open_target()
        if self.x_estimate_state != "approved":
            raise UserError(self.env._("Approve the estimate before converting it."))
        wizard = self.env["swd.estimate.wizard"].create(self._swd_wizard_vals())
        return {
            "type": "ir.actions.act_window", "name": self.env._("Convert estimate"), "res_model": wizard._name,
            "res_id": wizard.id, "views": [(False, "form")], "target": "new",
        }

    def _swd_wizard_vals(self):
        project = self.x_project_id
        return {
            "x_order_id": self.id, "x_partner_id": self.partner_id.id, "x_name": self._swd_work_title(),
            "x_property_id": self.x_property_id.id, "x_template_id": self.x_template_id.id,
            "x_mode": "contract" if project else "project", "x_project_id": project.id,
            "x_contract_id": project._swd_main_contract().id if project else False,
        }

    def _swd_work_title(self):
        return self.x_title or self.x_property_id.x_name or self.partner_id.name

    def action_swd_open_target(self):
        self.ensure_one()
        target = self.x_change_order_id or self.x_contract_id
        return {
            "type": "ir.actions.act_window", "res_model": target._name, "res_id": target.id, "views": [(False, "form")],
        }

    def action_swd_open_project(self):
        self.ensure_one()
        return self.x_project_id._swd_open_file()

    # ------------------------------------------------------------------
    # Conversion values
    # ------------------------------------------------------------------
    def _swd_priced_lines(self):
        return self.order_line.filtered(lambda l: not l.display_type and not l.x_is_fee)

    def _swd_notes_html(self):
        """Notas y opciones escritas en el estimado: pasan tal cual, sin sumarse al precio."""
        notes = self.order_line.filtered(lambda l: l.display_type == "line_note").mapped("name")
        return Markup("").join(Markup("<p>%s</p>") % escape(note) for note in notes)

    def _swd_contract_vals(self, project, template):
        signed_main = project.x_contract_ids.filtered(lambda c: c.x_contract_type == "main" and c.x_state != "cancelled")
        return {
            "x_title": self._swd_work_title(), "x_project_id": project.id, "x_estimate_id": self.id,
            "x_contract_type": "additional" if signed_main else "main",
            "x_signer_id": self.partner_id.id, "x_template_id": template.id, "x_fee_percent": self.x_fee_percent,
            "x_line_ids": [Command.create(vals) for vals in self._swd_priced_lines()._swd_contract_line_vals() + self._swd_tax_vals()],
        }

    def _swd_change_order_vals(self, project, contract):
        lines = [line._swd_change_order_line_vals() for line in self._swd_priced_lines()]
        return {
            "x_title": self._swd_work_title(), "x_project_id": project.id, "x_contract_id": contract.id,
            "x_reason": self._swd_notes_html() or False, "x_markup_percent": self.x_fee_percent,
            "x_pricing_mode": "cost_plus" if self.x_fee_percent else "lines",
            "x_line_ids": [Command.create(vals) for vals in lines + self._swd_tax_vals(change_order=True)],
        }

    def _swd_tax_vals(self, change_order=False):
        """Si el estimado llevaba impuesto, el acuerdo lo muestra en su propia línea y el total no cambia."""
        if not self.amount_tax:
            return []
        vals = {"x_sequence": 9000, "x_name": self.env._("Sales tax"), "x_price_unit": self.amount_tax, "x_no_fee": True}
        return [vals if change_order else dict(vals, x_category="other")]

    def _swd_check_converted_total(self, amount):
        """Lo que aprobó el cliente es lo que se contrata, al centavo."""
        if float_compare(amount, self.amount_total, precision_digits=2):
            raise UserError(self.env._(
                "The estimate adds up to %(estimate).2f but the new document adds up to %(document).2f.",
                estimate=self.amount_total, document=amount,
            ))

    def _swd_after_convert(self, contract):
        """Operaciones lo extiende para crear las ventanas y puertas del estimado."""


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    x_opening_ref = fields.Char(string="Opening", help="W01, D03…")
    x_location = fields.Char(string="Location")
    x_category = fields.Selection(LINE_CATEGORIES, string="Category", default="product")
    x_no_fee = fields.Boolean(string="No fee", help="Billed at cost: the contractor fee is not applied to this line.")
    x_is_fee = fields.Boolean(string="Fee line", readonly=True, copy=False)

    @api.model
    def default_get(self, fields_list):
        """En un estimado basta escribir el trabajo y el precio: el producto del catálogo es opcional."""
        values = super().default_get(fields_list)
        if self.env.context.get("swd_estimate") and "product_id" in fields_list and not values.get("display_type"):
            values.setdefault("product_id", self.env.ref("swd_contract.product_swd_work").id)
        return values

    def _swd_uom_codes(self):
        """Mapa id de unidad → código del contrato; una unidad desinstalada simplemente no aparece."""
        codes = {}
        for xmlid, code in UOM_XMLIDS.items():
            uom = self.env.ref(xmlid, raise_if_not_found=False)
            if uom:
                codes[uom.id] = code
        return codes

    def _swd_contract_line_vals(self):
        uom_codes = self._swd_uom_codes()
        return [
            {
                "x_sequence": line.sequence,
                "x_category": line.x_category or "other",
                "x_product_id": line.product_id.id,
                "x_name": line.name,
                "x_location": " · ".join(filter(None, [line.x_opening_ref, line.x_location])),
                "x_quantity": line.product_uom_qty,
                "x_uom": uom_codes.get(line.product_uom_id.id, "ea"),
                "x_price_unit": line.price_unit,
                "x_discount": line.discount,
                "x_unit_cost": line.product_id.standard_price,
                "x_no_fee": line.x_no_fee,
            }
            for line in self
        ]

    def _swd_change_order_line_vals(self):
        """La orden de cambio no lleva descuento por línea: se pasa el importe ya descontado."""
        self.ensure_one()
        whole = bool(self.discount)
        return {
            "x_sequence": self.sequence,
            "x_name": " · ".join(filter(None, [self.x_opening_ref, self.name])),
            "x_quantity": 1.0 if whole else self.product_uom_qty,
            "x_uom": "ls" if whole else self._swd_uom_codes().get(self.product_uom_id.id, "ea"),
            "x_price_unit": self.price_subtotal if whole else self.price_unit,
            "x_unit_cost": self.product_id.standard_price * (self.product_uom_qty if whole else 1.0),
            "x_no_fee": self.x_no_fee,
        }
