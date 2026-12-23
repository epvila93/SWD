from odoo import api, fields, models
from odoo.exceptions import UserError

UOM_SELECTION = [
    ("ea", "EA"),
    ("sf", "SF"),
    ("lf", "LF"),
    ("day", "Day"),
    ("hour", "Hour"),
    ("ls", "Lump sum"),
]
LINE_CATEGORIES = [
    ("product", "Products / materials"),
    ("supply", "Supply"),
    ("installation", "Installation"),
    ("permits", "Permits & engineering"),
    ("modifications", "Structural modifications"),
    ("finishes", "Finishes"),
    ("other", "Other"),
]


class SwdContractLine(models.Model):
    _name = "swd.contract.line"
    _description = "Contract Scope Line"
    _order = "x_contract_id, x_sequence, id"
    _rec_name = "x_name"

    x_contract_id = fields.Many2one("swd.contract", required=True, ondelete="cascade", index=True, string="Contract")
    x_sequence = fields.Integer(default=10, string="Sequence")
    x_category = fields.Selection(LINE_CATEGORIES, string="Category", default="other")
    x_product_id = fields.Many2one("product.product", string="Product")
    x_name = fields.Text(string="Description", required=True, translate=True)
    x_reference = fields.Char(string="Reference", help="Supplier quote, product approval or note.")
    x_location = fields.Char(string="Location / opening")
    x_quantity = fields.Float(string="Qty", default=1.0, digits="Product Unit")
    x_uom = fields.Selection(UOM_SELECTION, string="Unit", default="ls", required=True)
    x_price_unit = fields.Monetary(string="Unit price", currency_field="x_currency_id")
    x_discount = fields.Float(string="Disc. %")
    x_subtotal = fields.Monetary(
        string="Amount", compute="_compute_x_subtotal", store=True, currency_field="x_currency_id"
    )
    x_unit_cost = fields.Monetary(groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting", string="Unit cost", currency_field="x_currency_id")
    x_cost_subtotal = fields.Monetary(
        groups="swd_base.group_swd_sales,swd_base.group_swd_purchasing,swd_base.group_swd_accounting",
        string="Cost", compute="_compute_x_subtotal", store=True, currency_field="x_currency_id",
    )
    x_no_fee = fields.Boolean(string="No fee", help="Billed at cost: the contractor fee is not applied to this line.")
    x_is_optional = fields.Boolean(string="Option / alternative")
    x_option_accepted = fields.Boolean(string="Option accepted")
    x_included = fields.Boolean(compute="_compute_x_included", store=True, string="In contract value")
    x_currency_id = fields.Many2one(related="x_contract_id.x_currency_id")

    @api.depends("x_quantity", "x_price_unit", "x_discount", "x_unit_cost")
    def _compute_x_subtotal(self):
        for line in self:
            gross = line.x_quantity * line.x_price_unit
            line.x_subtotal = gross * (1 - (line.x_discount or 0.0) / 100.0)
            line.x_cost_subtotal = line.x_quantity * line.x_unit_cost

    @api.depends("x_is_optional", "x_option_accepted")
    def _compute_x_included(self):
        """Options the client rejects must never increase the contract value."""
        for line in self:
            line.x_included = not line.x_is_optional or line.x_option_accepted

    @api.onchange("x_product_id")
    def _onchange_x_product_id(self):
        if self.x_product_id:
            self.x_name = self.x_product_id.get_product_multiline_description_sale()
            self.x_price_unit = self.x_product_id.lst_price
            self.x_unit_cost = self.x_product_id.standard_price

    def _swd_uom_label(self):
        """Unidad visible y traducida para documentos y portal."""
        return dict(self._fields["x_uom"]._description_selection(self.env)).get(self.x_uom, "")

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._swd_check_editable()
        return lines

    def write(self, vals):
        self._swd_check_editable()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_check_editable(self):
        self._swd_check_editable()

    def _swd_check_editable(self):
        if self.env.context.get("swd_force_write"):
            return
        locked = self.mapped("x_contract_id").filtered(lambda c: c.x_state not in ("draft", "negotiation"))
        if locked:
            raise UserError(
                self.env._("Scope of %s is frozen. Use a change order or a new revision.", locked[0].display_name)
            )
