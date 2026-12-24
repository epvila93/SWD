from odoo import api, fields, models

OPENING_STATES = [
    ("to_measure", "To measure"),
    ("verified", "Measured & verified"),
    ("approved", "Approved"),
    ("ordered", "Ordered"),
    ("production", "In production"),
    ("backorder", "Backorder"),
    ("received", "Received"),
    ("installed", "Installed"),
    ("corrected", "Corrected"),
]
ORDERED_STATES = ("ordered", "production", "backorder", "received", "installed", "corrected")
MEASURE_FIELDS = ("x_width_verified", "x_height_verified", "x_width_estimated", "x_height_estimated", "x_configuration")
CHECKLIST = [
    ("x_chk_removal", "Removal"),
    ("x_chk_preparation", "Preparation"),
    ("x_chk_installation", "Installation"),
    ("x_chk_waterproofing", "Waterproofing"),
    ("x_chk_inspection", "Inspection"),
    ("x_chk_finishes", "Finishes"),
]

EIGHTHS = ("", "⅛", "¼", "⅜", "½", "⅝", "¾", "⅞")


def _inches(value):
    """36.5 se lee en obra como 36½"."""
    whole, eighths = divmod(value * 8, 8)
    return f'{whole:g}{EIGHTHS[int(eighths)]}"' if eighths.is_integer() else f'{value:g}"'


class SwdOpening(models.Model):
    """An opening is the hole in the wall; the product is what fills it. Both are tracked."""

    _name = "swd.opening"
    _description = "Opening / Product Unit"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "x_project_id, x_code"
    _rec_name = "x_code"

    x_code = fields.Char(string="Mark", required=True, help="W01, D03, E01…")
    x_project_id = fields.Many2one("project.project", string="Project", required=True, index=True,
                                   domain=[("x_is_swd", "=", True)])
    x_contract_id = fields.Many2one("swd.contract", string="Contract", domain="[('x_project_id', '=', x_project_id)]")
    x_location = fields.Char(string="Location", translate=True)
    x_level = fields.Char(string="Level")
    x_opening_type = fields.Selection(
        [("window", "Window"), ("door", "Door"), ("slider", "Sliding door"), ("storefront", "Storefront"),
         ("mullion", "Mullion"), ("garage", "Garage door"), ("other", "Other")],
        string="Type", default="window",
    )
    x_product_id = fields.Many2one("product.product", string="Product")
    x_system = fields.Char(string="System / model", help="ES-SGD2020, ES-8000…")
    x_configuration = fields.Char(string="Configuration", help="XO, OX, 1 LITE…")
    x_manufacturer_id = fields.Many2one("res.partner", string="Manufacturer / supplier")
    x_frame_finish = fields.Char(string="Frame finish")
    x_glass = fields.Char(string="Glass composition")
    x_impact = fields.Boolean(string="Impact rated", default=True)
    x_low_e = fields.Boolean(string="Low-E")
    x_approval_ref = fields.Char(string="NOA / FL approval")
    x_design_pressure = fields.Char(string="Design pressure")
    x_install_condition = fields.Text(string="Installation condition", help="Buck, sill/recess, anchors per approved documents.")
    x_width_estimated = fields.Float(string="Estimated width (in)")
    x_height_estimated = fields.Float(string="Estimated height (in)")
    x_width_verified = fields.Float(string="Verified width (in)")
    x_height_verified = fields.Float(string="Verified height (in)")
    x_size_label = fields.Char(
        string="Size", compute="_compute_x_size_label", store=True, readonly=False,
        help='Display size, e.g. 69" × 109¾". Filled in from width and height.',
    )
    x_quantity = fields.Integer(string="Qty", default=1)
    x_currency_id = fields.Many2one(related="x_project_id.x_currency_id")
    x_unit_cost = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", string="Unit cost", currency_field="x_currency_id")
    x_unit_price = fields.Monetary(string="Unit price", currency_field="x_currency_id")
    x_cost_total = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", compute="_compute_x_totals", store=True, currency_field="x_currency_id", string="Cost")
    x_state = fields.Selection(OPENING_STATES, string="Status", default="to_measure", tracking=True)
    x_purchase_line_id = fields.Many2one("purchase.order.line", string="Purchase line", copy=False)
    x_purchase_id = fields.Many2one(related="x_purchase_line_id.order_id", store=True, string="Purchase order")
    x_qty_received = fields.Float(related="x_purchase_line_id.qty_received", string="Received")
    x_delivery_state = fields.Selection(
        [("not_ordered", "Not ordered"), ("pending", "Pending"), ("partial", "Partial / backorder"), ("received", "Received")],
        compute="_compute_x_delivery_state", compute_sudo=True, string="Delivery",
    )
    x_expected_date = fields.Date(string="Expected delivery")
    x_revision_alert = fields.Boolean(string="Revised after ordering", copy=False, tracking=True)
    x_portal_visible = fields.Boolean(string="Show on portal", default=True)
    x_chk_removal = fields.Boolean(string="Removal")
    x_chk_preparation = fields.Boolean(string="Preparation")
    x_chk_installation = fields.Boolean(string="Installation")
    x_chk_waterproofing = fields.Boolean(string="Waterproofing")
    x_chk_inspection = fields.Boolean(string="Inspection")
    x_chk_finishes = fields.Boolean(string="Finishes")
    x_defect_note = fields.Text(string="Defect / claim")

    _unique_code = models.Constraint("UNIQUE(x_project_id, x_code)", "Each mark is unique within its project.")

    @api.onchange("x_project_id")
    def _onchange_x_project_id(self):
        if self.x_contract_id.x_project_id != self.x_project_id:
            self.x_contract_id = self.x_project_id._swd_main_contract()

    @api.onchange("x_product_id")
    def _onchange_x_product_id(self):
        """El catálogo rellena la ficha técnica y los precios; todo se puede ajustar después."""
        product = self.x_product_id
        if not product:
            return
        self.x_system = product.default_code or product.name
        self.x_manufacturer_id = product.x_swd_manufacturer_id or self.x_manufacturer_id
        self.x_approval_ref = product.x_swd_approval_ref or self.x_approval_ref
        self.x_unit_cost = product.standard_price or self.x_unit_cost
        self.x_unit_price = product.list_price or self.x_unit_price

    @api.depends("x_quantity", "x_unit_cost")
    def _compute_x_totals(self):
        for opening in self:
            opening.x_cost_total = opening.x_quantity * opening.x_unit_cost

    @api.depends("x_width_estimated", "x_height_estimated", "x_width_verified", "x_height_verified")
    def _compute_x_size_label(self):
        """La medida verificada manda; sin medidas se respeta lo que alguien escribió."""
        for opening in self:
            width = opening.x_width_verified or opening.x_width_estimated
            height = opening.x_height_verified or opening.x_height_estimated
            opening.x_size_label = f"{_inches(width)} × {_inches(height)}" if width and height else opening.x_size_label

    @api.depends("x_purchase_line_id.qty_received", "x_purchase_line_id.product_qty", "x_purchase_line_id.order_id.state")
    def _compute_x_delivery_state(self):
        for opening in self:
            line = opening.x_purchase_line_id
            if not line or line.order_id.state not in ("purchase", "done"):
                opening.x_delivery_state = "not_ordered"
            elif line.qty_received >= line.product_qty:
                opening.x_delivery_state = "received"
            elif line.qty_received > 0:
                opening.x_delivery_state = "partial"
            else:
                opening.x_delivery_state = "pending"

    def write(self, vals):
        """Measurements of ordered products are never overwritten silently."""
        changed = [f for f in MEASURE_FIELDS if f in vals]
        if changed and not self.env.context.get("swd_skip_revision"):
            for opening in self.filtered(lambda o: o.x_state in ORDERED_STATES):
                opening._swd_record_revision(vals, changed)
        return super().write(vals)

    def _swd_record_revision(self, vals, changed):
        self.x_revision_alert = True
        # El historial del registro conserva fecha, autor y valores: no hace falta un modelo aparte.
        self.message_post(body=self.env._(
            "Measurement revised after ordering. Before: %(old)s. After: %(new)s. Check purchase order %(po)s.",
            old=", ".join(f"{self._fields[f]._description_string(self.env)} {self[f]}" for f in changed),
            new=", ".join(f"{self._fields[f]._description_string(self.env)} {vals[f]}" for f in changed),
            po=self.x_purchase_id.name or "-",
        ))
        if self.x_purchase_id.user_id:
            self.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=self.x_purchase_id.user_id.id,
                summary=self.env._("Opening %s revised after ordering", self.x_code),
            )

    def action_mark_installed(self):
        """Delivered products are never marked installed automatically."""
        self.write({"x_state": "installed", "x_chk_installation": True})

    def action_acknowledge_revision(self):
        self.write({"x_revision_alert": False})
