from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    x_project_id = fields.Many2one(
        "project.project", string="Project", index=True, domain=[("x_is_swd", "=", True)]
    )
    x_contract_id = fields.Many2one(
        "swd.contract", string="Contract", domain="[('x_project_id', '=', x_project_id)]"
    )
    x_external_ref = fields.Char(string="Supplier order / quote no.")
    x_supplier_revision = fields.Char(string="Supplier revision")
    x_promised_date = fields.Date(string="Promised date")
    x_is_late = fields.Boolean(compute="_compute_x_is_late", string="Late")

    def _compute_x_is_late(self):
        today = fields.Date.context_today(self)
        for order in self:
            pending = any(l.qty_received < l.product_qty for l in order.order_line if not l.display_type)
            order.x_is_late = bool(order.x_promised_date and order.x_promised_date < today and pending)


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    x_opening_ids = fields.One2many("swd.opening", "x_purchase_line_id", string="Openings")
    x_project_id = fields.Many2one(
        "project.project", compute="_compute_x_project_id", store=True, readonly=False, index=True,
        string="Project",
    )
    x_commitment_open = fields.Monetary(
        compute="_compute_x_commitment_open", string="Open commitment", currency_field="currency_id"
    )

    @api.depends("order_id.x_project_id")
    def _compute_x_project_id(self):
        for line in self:
            line.x_project_id = line.order_id.x_project_id

    @api.depends("price_subtotal", "qty_invoiced", "price_unit", "order_id.state")
    def _compute_x_commitment_open(self):
        """A PO is a commitment; once billed it becomes cost and must not count twice."""
        for line in self:
            if line.order_id.state not in ("purchase", "done"):
                line.x_commitment_open = 0.0
                continue
            line.x_commitment_open = max(line.price_subtotal - line.qty_invoiced * line.price_unit, 0.0)


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    # Contrato al que se carga el costo de una factura de proveedor. Viene de la orden de compra;
    # una factura sin orden (ferretería, flete, permiso) lo elige a mano.
    x_cost_contract_id = fields.Many2one(
        "swd.contract", string="Cost contract", compute="_compute_x_cost_contract_id", store=True, readonly=False,
        index=True, domain="[('x_project_id', '=', x_project_id)]",
    )

    @api.depends("purchase_line_id.order_id.x_contract_id")
    def _compute_x_cost_contract_id(self):
        for line in self:
            contract = line.purchase_line_id.order_id.x_contract_id
            if contract or not line.x_cost_contract_id:
                line.x_cost_contract_id = contract
