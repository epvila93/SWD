import base64
import io

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from odoo import Command, fields

SKIP = {"swd_skip_compliance": True, "swd_skip_pdf": True, "mail_notrack": True, "tracking_disable": True}


class DemoBuilder:
    """Create one project through the real business methods (send, sign, post, pay)."""

    def __init__(self, env, project):
        self.env = env(context=dict(env.context, **SKIP))
        self.project = project
        self.contracts = {}
        self.orders = {}

    # ------------------------------------------------------------------
    # Agreements
    # ------------------------------------------------------------------
    def contract(self, spec, contractor=None):
        """Create, send and sign a contract; returns the signed record."""
        vals = {
            "x_title": spec["title"],
            "x_project_id": self.project.id,
            "x_contract_type": spec["type"],
            "x_fee_percent": spec.get("fee", 0.0),
            "x_date": spec["date"],
            "x_duration_text": spec.get("duration"),
            "x_contractor_id": contractor.id if contractor else False,
            "x_responsible_id": self.env.ref("base.user_admin").id,
            "x_line_ids": [Command.create(self._line_vals(line)) for line in spec["lines"]],
            "x_milestone_ids": [Command.create(self._milestone_vals(m, i)) for i, m in enumerate(spec["milestones"])],
        }
        record = self.env["swd.contract"].create(vals)
        self.contracts[spec["key"]] = record
        if spec.get("state", "signed") != "draft":
            record.action_send()
        if spec.get("state", "signed") == "signed":
            record._swd_sign({"name": self.project.partner_id.name, "channel": "paper", "date": spec["date"]})
        return record

    @staticmethod
    def _line_vals(line):
        """Línea (texto, referencia, importe, categoría) con opcionales: cantidad, unidad y "sin honorario"."""
        name, ref, amount, category, *more = line
        qty, uom, no_fee = (more + [1, "ls", False][len(more):])
        return {"x_no_fee": no_fee, "x_name": name, "x_reference": ref, "x_quantity": qty, "x_uom": uom,
                "x_price_unit": amount / qty, "x_category": category, "x_unit_cost": amount / qty * 0.72}

    @staticmethod
    def _milestone_vals(milestone, index):
        name, percent, trigger, note, due_days = milestone
        return {"x_sequence": index + 1, "x_name": name, "x_percent": percent, "x_trigger_type": trigger,
                "x_trigger_note": note, "x_due_days": due_days, "x_due_business_days": bool(due_days)}

    def credit(self, spec):
        contract = self.contracts[spec["contract"]]
        credit = self.env["swd.adjustment"].create({
            "x_contract_id": contract.id, "x_name": spec["reason"], "x_amount": spec["amount"], "x_date": spec["date"],
            "x_milestone_id": contract.x_milestone_ids.sorted("x_sequence")[spec["milestone"]].id,
        })
        credit.action_approve()

    def change_order(self, spec):
        """Create a change order in the requested state (draft, sent or approved)."""
        order = self.env["swd.change.order"].create({
            "x_title": spec["title"], "x_project_id": self.project.id, "x_origin": spec["origin"],
            "x_contract_id": self.contracts[spec["contract"]].id if spec.get("contract") else False,
            "x_date": spec["date"], "x_reason": f"<p>{spec['reason']}</p>", "x_added_days": spec.get("days", 0),
            "x_payment_terms_text": spec.get("terms"),
            "x_pricing_mode": "cost_plus" if spec.get("fee") else "lines", "x_markup_percent": spec.get("fee", 0.0),
            "x_line_ids": [Command.create({"x_name": name, "x_price_unit": amount, "x_unit_cost": amount * 0.8})
                           for name, amount in spec["lines"]],
        })
        order.write({"x_milestone_ids": [Command.create(dict(self._milestone_vals(m, i), x_contract_id=order.x_contract_id.id))
                                         for i, m in enumerate(spec.get("milestones", []))]})
        self.orders[spec["key"]] = order
        self._advance_order(order, spec)
        return order

    def _advance_order(self, order, spec):
        if spec["state"] in ("sent", "approved"):
            order.action_send()
        if spec["state"] == "approved":
            order._swd_sign({"name": self.project.partner_id.name, "channel": "paper", "date": spec.get("signed")})

    # ------------------------------------------------------------------
    # Milestones, invoices and payments
    # ------------------------------------------------------------------
    def milestone(self, key, index):
        source = self.contracts.get(key) or self.orders[key]
        return source.x_milestone_ids.sorted("x_sequence")[index]

    def condition(self, key, index, date):
        self.milestone(key, index)._swd_mark_condition_met(fields.Date.to_date(date))

    def pay(self, event):
        """Invoice the milestones of one real bank event and register a single payment for them."""
        lines = [(self.milestone(key, index), amount) for key, index, amount in event["items"]]
        for milestone, _amount in lines:
            if not milestone.x_condition_met:
                milestone._swd_mark_condition_met(fields.Date.to_date(event["date"]))
        invoice = self.invoice(lines, event["date"])
        payment = self._register(invoice, event)
        for milestone, amount in lines:
            self.allocate(payment, milestone, amount, invoice)
        return payment

    def invoice(self, lines, date, due_date=None):
        product = self.env.ref("swd_contract.product_swd_milestone")
        move = self.env["account.move"].create({
            "move_type": "out_invoice", "partner_id": self.project.partner_id.id, "x_project_id": self.project.id,
            "invoice_date": date,
            "invoice_date_due": due_date or fields.Date.add(fields.Date.to_date(date), days=3),
            "invoice_line_ids": [Command.create({
                "product_id": product.id, "name": m.display_name, "quantity": 1, "price_unit": amount,
                "tax_ids": [Command.clear()], "x_milestone_id": m.id}) for m, amount in lines],
        })
        move.action_post()
        return move

    def _register(self, invoice, event):
        wizard = self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=invoice.ids
        ).create({"payment_date": event["date"], "communication": event["memo"]})
        payment = wizard._create_payments()
        payment.write({"x_project_id": self.project.id, "x_swd_method": event["method"]})
        return payment

    def advance(self, event):
        """Money received before any invoice: recorded once, applied to the milestone."""
        payment = self.raw_payment(event)
        for key, index, amount in event["items"]:
            self.allocate(payment, self.milestone(key, index), amount)
        return payment

    def raw_payment(self, event):
        payment = self.env["account.payment"].create({
            "payment_type": "inbound", "partner_type": "customer", "partner_id": self.project.partner_id.id,
            "amount": event["amount"], "date": event["date"], "memo": event["memo"], "x_project_id": self.project.id,
            "x_swd_method": event["method"], "x_cash_state": event.get("cash_state", "confirmed"),
        })
        payment.action_post()
        return payment

    def allocate(self, payment, milestone, amount, invoice=None):
        return self.env["swd.payment.allocation"].create({
            "x_payment_id": payment.id, "x_milestone_id": milestone.id, "x_amount": amount,
            "x_invoice_id": invoice.id if invoice else False,
        })

    # ------------------------------------------------------------------
    # Files
    # ------------------------------------------------------------------
    def document(self, title, doc_type, date, published=True):
        """Attach a generated one-page PDF; real documents replace it later."""
        return self.env["ir.attachment"].create({
            "name": f"{title}.pdf", "datas": base64.b64encode(demo_pdf(title)), "mimetype": "application/pdf",
            "res_model": "project.project", "res_id": self.project.id, "x_swd_project_id": self.project.id,
            "x_swd_doc_type": doc_type, "x_swd_title": title, "x_swd_doc_date": date, "x_swd_published": published,
        })

    def photo(self, label):
        return self.env["ir.attachment"].create({
            "name": f"{label}.png", "datas": base64.b64encode(demo_png(label)), "mimetype": "image/png",
            "res_model": "project.project", "res_id": self.project.id, "x_swd_project_id": self.project.id,
            "x_swd_doc_type": "photo", "x_swd_title": label,
        })


def demo_pdf(title):
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=letter)
    page.setFont("Helvetica-Bold", 16)
    page.drawString(72, 720, title)
    page.setFont("Helvetica", 10)
    page.drawString(72, 700, "TEST DOCUMENT — fictitious data generated for the SWD test environment.")
    page.showPage()
    page.save()
    return buffer.getvalue()


def demo_png(label):
    image = Image.new("RGB", (640, 480), (226, 234, 236))
    draw = ImageDraw.Draw(image)
    for x0, y0, color in ((40, 40, (14, 111, 99)), (330, 40, (14, 111, 99)), (40, 250, (14, 111, 99)), (330, 250, (27, 37, 42))):
        draw.rectangle([x0, y0, x0 + 270, y0 + 190], fill=color)
    draw.text((50, 450), label, fill=(16, 22, 25))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def receive_partial(picking, received_line_ids):
    """Receive the listed purchase lines in full; the rest becomes a backorder."""
    for move in picking.move_ids:
        is_received = move.purchase_line_id.id in received_line_ids
        move.quantity = move.product_uom_qty if is_received else 0.0
        move.picked = is_received
    result = picking.button_validate()
    if isinstance(result, dict) and result.get("res_model") == "stock.backorder.confirmation":
        wizard = picking.env["stock.backorder.confirmation"].with_context(result["context"]).create({})
        wizard.process()
