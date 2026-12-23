from odoo import Command
from odoo.tests import TransactionCase

SKIP = {"swd_skip_compliance": True, "swd_skip_pdf": True, "tracking_disable": True, "mail_notrack": True}


class SwdContractCase(TransactionCase):
    """Shared fixtures: one client, one property, one construction file."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, **SKIP))
        if not cls.env.company.chart_template:
            cls.env["account.chart.template"].try_loading("generic_coa", cls.env.company, install_demo=False)
        cls.client = cls.env["res.partner"].create({"name": "Test Client LLC", "is_company": True})
        cls.other_client = cls.env["res.partner"].create({"name": "Other Client", "is_company": True})
        prop = cls.env["swd.property"].create({"x_partner_id": cls.client.id, "x_street": "1 Test Way"})
        cls.project = cls.env["project.project"].create(
            {"name": "Test file", "x_is_swd": True, "partner_id": cls.client.id, "x_property_id": prop.id}
        )

    @classmethod
    def _contract(cls, amount, percents, title="Main"):
        return cls.env["swd.contract"].create({
            "x_title": title,
            "x_project_id": cls.project.id,
            "x_line_ids": [Command.create({"x_name": "Scope", "x_price_unit": amount})],
            "x_milestone_ids": [
                Command.create({"x_sequence": i, "x_name": f"M{i}", "x_percent": pct,
                                "x_trigger_type": "signing" if i == 0 else "completion"})
                for i, pct in enumerate(percents)
            ],
        })

    @classmethod
    def _signed(cls, amount, percents, title="Main"):
        contract = cls._contract(amount, percents, title)
        contract.action_send()
        contract._swd_sign({"name": "Owner", "channel": "paper"})
        return contract

    @classmethod
    def _change_order(cls, contract, amount, state="approved"):
        order = cls.env["swd.change.order"].create({
            "x_title": "Extra", "x_project_id": cls.project.id, "x_contract_id": contract.id,
            "x_line_ids": [Command.create({"x_name": "Extra work", "x_price_unit": amount})],
        })
        if state in ("sent", "approved"):
            order.action_send()
        if state == "approved":
            order._swd_sign({"name": "Owner", "channel": "paper"})
        return order

    def _payment(self, amount, partner=None):
        payment = self.env["account.payment"].create({
            "payment_type": "inbound", "partner_type": "customer", "partner_id": (partner or self.client).id,
            "amount": amount, "x_project_id": self.project.id,
        })
        payment.action_post()
        return payment

    def _invoice(self, milestone, amount):
        product = self.env.ref("swd_contract.product_swd_milestone")
        return self.env["account.move"].create({
            "move_type": "out_invoice", "partner_id": self.client.id, "x_project_id": self.project.id,
            "invoice_date": "2026-12-01",
            "invoice_line_ids": [Command.create({"product_id": product.id, "name": "M", "price_unit": amount,
                                                "tax_ids": [Command.clear()], "x_milestone_id": milestone.id})],
        })
