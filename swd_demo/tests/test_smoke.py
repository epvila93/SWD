from lxml import etree

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import HttpCase, tagged

PORTAL_PAGES = ("", "/contracts", "/orders", "/payments", "/schedule", "/progress", "/documents", "/contact")
SWD_MODELS = (
    "swd.property", "swd.contract", "swd.change.order", "swd.milestone", "swd.adjustment", "swd.payment.allocation",
    "swd.client.note", "swd.opening", "swd.cost.entry", "swd.labor.line", "swd.permit", "swd.punch.item",
    "swd.trade.progress", "swd.project.update", "swd.compliance.doc", "swd.terms.template", "swd.document.version",
)


@tagged("post_install", "-at_install", "swd")
class TestSmoke(HttpCase):
    """Every page, view and PDF renders with the pilot data; a client can sign a change order end to end."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env["project.project"].search([("name", "=like", "19 Sandpiper Curve%")], limit=1)
        cls.owner = cls.env["res.users"].search([("login", "=", "robert.pierce@client.test")])
        cls.owner.password = "owner_test_1"
        cls.rep = cls.env["res.users"].search([("login", "=", "james.whitmore@client.test")])
        cls.rep.password = "rep_test_1"

    def test_portal_pages_render(self):
        self.authenticate("robert.pierce@client.test", "owner_test_1")
        for page in PORTAL_PAGES:
            response = self.url_open(f"/my/swd/{self.project.id}{page}")
            self.assertEqual(response.status_code, 200, page)
        contract = self.project.x_contract_ids[:1]
        self.assertEqual(self.url_open(f"/my/swd/{self.project.id}/contract/{contract.id}").status_code, 200)
        self.assertEqual(self.url_open("/my/swd?all=1").status_code, 200)
        self.assertEqual(self.url_open("/my").status_code, 200)

    def test_portal_hides_internal_data(self):
        self.authenticate("robert.pierce@client.test", "owner_test_1")
        body = self.url_open(f"/my/swd/{self.project.id}/documents").text
        self.assertNotIn("INTERNAL", body)
        body = self.url_open(f"/my/swd/{self.project.id}/payments").text
        self.assertNotIn("000012345678", body)

    def test_representative_cannot_sign(self):
        order = self.project.x_change_order_ids.filtered(lambda o: o.x_state == "sent")
        self.authenticate("james.whitmore@client.test", "rep_test_1")
        response = self.url_open(f"/my/swd/{self.project.id}/co/{order.id}/sign",
                                 data={"name": "James", "csrf_token": self._csrf()})
        self.assertEqual(response.status_code, 403)
        self.env.invalidate_all()
        self.assertEqual(order.x_state, "sent")

    def test_owner_signs_change_order_once(self):
        order = self.project.x_change_order_ids.filtered(lambda o: o.x_state == "sent")
        value_before = self.project._swd_financials()["current"]
        self.authenticate("robert.pierce@client.test", "owner_test_1")
        self.url_open(f"/my/swd/{self.project.id}/co/{order.id}/sign", data=self._sign_form(order))
        self.env.invalidate_all()
        self.assertEqual(order.x_state, "approved")
        self.assertAlmostEqual(self.project._swd_financials()["current"], value_before + order.x_amount, places=2)
        superseded = self.project.x_change_order_ids.filtered(lambda o: o.x_state == "superseded")
        self.assertEqual(len(superseded), 1)
        self.url_open(f"/my/swd/{self.project.id}/co/{superseded.id}/sign",
                      data={"name": "Robert Pierce", "csrf_token": self._csrf()})
        self.env.invalidate_all()
        self.assertEqual(superseded.x_state, "superseded")

    def test_portal_signature_needs_consent_and_current_version(self):
        order = self.project.x_change_order_ids.filtered(lambda o: o.x_state == "sent")
        self.authenticate("robert.pierce@client.test", "owner_test_1")
        url = f"/my/swd/{self.project.id}/co/{order.id}/sign"
        cases = {
            "signature": dict(self._sign_form(order), consent=""),
            "changed": dict(self._sign_form(order), token="stale"),
        }
        for code, form in cases.items():
            response = self.url_open(url, data=form)
            self.assertIn(f"message={code}", response.url)
            self.env.invalidate_all()
            self.assertEqual(order.x_state, "sent", code)
        no_ink = dict(self._sign_form(order), signature="")
        self.url_open(url, data=no_ink)
        self.env.invalidate_all()
        self.assertEqual(order.x_state, "sent")

    def test_portal_shows_fee_and_hides_costs(self):
        """Costo más honorario: el cliente ve líneas y honorario pactado, nunca costos ni ganancia."""
        fence = self.project.x_contract_ids.filtered(lambda c: c.x_title == "Fence")
        self.assertEqual((fence.x_fee_amount, fence.x_signed_amount), (9000.0, 54000.0))
        self.authenticate("robert.pierce@client.test", "owner_test_1")
        body = self.url_open(f"/my/swd/{self.project.id}/contract/{fence.id}").text
        self.assertIn("Contractor overhead and profit (20%)", body)
        self.assertIn("9,000.00", body)
        for page in PORTAL_PAGES:
            body = self.url_open(f"/my/swd/{self.project.id}{page}").text
            for word in ("Internal cost", "Expected profit", "Spent"):
                self.assertNotIn(word, body, page)

    def test_console_lists_unanswered_client_notes(self):
        """La consola avisa de lo que falta responder y deja de avisar al contestar."""
        project = self.env["project.project"]
        note = project._swd_dashboard_alerts()["client_notes"]
        self.assertEqual(note.x_subject, "E01 — Front entry pivot door")
        self.assertEqual(project.swd_alert_action("client_notes")["res_id"], note.id)
        note.x_reply = "We will call you"
        note.action_reply()
        self.assertFalse(project._swd_dashboard_alerts()["client_notes"])

    def test_client_approves_estimate_online(self):
        """Firmar el estimado en línea lo aprueba, sin crear entregas ni tareas."""
        order = self.env["sale.order"].search([("x_estimate_state", "=", "sent")], limit=1)
        pickings = self.env["stock.picking"].search_count([])
        url = order.get_portal_url()
        self.assertEqual(self.url_open(url).status_code, 200)
        order.action_confirm()
        self.assertEqual(order.x_estimate_state, "approved")
        self.assertEqual(self.env["stock.picking"].search_count([]), pickings)
        self.assertEqual(self.url_open(url).status_code, 200)

    def test_portal_never_serves_supplier_documents(self):
        self.authenticate("robert.pierce@client.test", "owner_test_1")
        bills = self.env["account.move"].search([("x_project_id", "=", self.project.id), ("move_type", "=", "in_invoice")])
        outbound = self.env["account.payment"].search([("x_project_id", "=", self.project.id), ("payment_type", "=", "outbound")])
        for bill in bills[:2]:
            self.assertEqual(self.url_open(f"/my/swd/{self.project.id}/pdf/invoice/{bill.id}").status_code, 404)
        for payment in outbound[:2]:
            self.assertEqual(self.url_open(f"/my/swd/{self.project.id}/pdf/receipt/{payment.id}").status_code, 404)
        body = self.url_open(f"/my/swd/{self.project.id}/orders?message=Call+555-0100+to+pay").text
        self.assertNotIn("555-0100", body)

    def _sign_form(self, record):
        return {"name": "Robert Pierce", "signature": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAQAAAACCAIAAADwyuo0AAAAEklEQVR4nGMUMvJigAEmBiQAAA1mAJI1takVAAAAAElFTkSuQmCC", "consent": "1",
                "token": record._swd_sign_token(), "csrf_token": self._csrf()}

    def _csrf(self):
        page = self.url_open(f"/my/swd/{self.project.id}/contact").text
        marker = 'name="csrf_token" value="'
        start = page.index(marker) + len(marker)
        return page[start:page.index('"', start)]

    def test_backend_views_load(self):
        for model in SWD_MODELS + ("project.project", "account.move", "account.payment", "purchase.order", "sale.order"):
            self.env[model].get_views([(False, "list"), (False, "form"), (False, "search")])
        for xmlid in ("swd_base.swd_project_view_form", "swd_contract.swd_invoice_wizard_view_form",
                      "swd_contract.swd_payment_split_wizard_view_form"):
            self.assertTrue(self.env.ref(xmlid))

    def test_records_open_for_each_role(self):
        """Cargar una vista no calcula sus campos: aquí se leen los datos como al abrir el registro."""
        for login in ("admin", "sales@swd.test", "accounting@swd.test", "site@swd.test"):
            user = self.env["res.users"].search([("login", "=", login)])
            self.assertTrue(user, login)
            for name in ("project.project", *SWD_MODELS):
                model = self.env[name].with_user(user)
                if not model.has_access("read"):
                    continue
                with self.subTest(login=login, model=name):
                    arch = etree.fromstring(model.get_view(view_type="form")["arch"])
                    names = {node.get("name") for node in arch.xpath("//field[not(ancestor::field)]")}
                    self.assertTrue(names)
                    model.search([], limit=3).read(list(names))

    def test_dashboard_payload(self):
        data = self.env["project.project"].swd_dashboard_data()
        self.assertTrue(data["projects"])
        attention = {row["kind"]: row for row in data["attention"]}
        self.assertEqual(attention["unsigned_orders"]["count"], 3)
        for kind in attention:
            self.assertTrue(self.env["project.project"].swd_alert_action(kind)["domain"])
        self.assertEqual((attention["approved_estimates"]["count"], attention["sent_estimates"]["count"]), (1, 1))
        for kind in ("client", "file", "change_order", "payment", "opening", "estimate"):
            self.assertTrue(self.env["project.project"].swd_quick_action(kind))

    def test_dashboard_by_role(self):
        """Ventas y contabilidad abren la consola y solo ven los botones que pueden usar."""
        expected = {"sales@swd.test": ("file", "payment"), "accounting@swd.test": ("payment", "file")}
        for login, (allowed, hidden) in expected.items():
            user = self.env["res.users"].search([("login", "=", login)])
            data = self.env["project.project"].with_user(user).swd_dashboard_data()
            self.assertIn(allowed, data["allowed"])
            self.assertNotIn(hidden, data["allowed"])
            for row in data["attention"]:
                if row["can_open"]:
                    self.env["project.project"].with_user(user).swd_alert_action(row["kind"])

    def test_field_and_portal_users_cannot_reach_the_console(self):
        for login in ("installer@swd.test", "site@swd.test", "purchasing@swd.test"):
            projects = self.env["project.project"].with_user(self.env["res.users"].search([("login", "=", login)]))
            with self.assertRaises(AccessError):
                projects.swd_dashboard_data()
            with self.assertRaises(AccessError):
                projects.swd_alert_action("eligible")

    def test_installer_cannot_publish_files(self):
        installer = self.env["res.users"].search([("login", "=", "installer@swd.test")])
        with self.assertRaises(AccessError):
            self.env["ir.attachment"].with_user(installer).create({"name": "x.txt", "raw": b"x", "x_swd_published": True})

    def test_other_company_sees_nothing(self):
        """Una segunda empresa no ve contratos, hitos ni cifras de la primera."""
        other = self.env["res.company"].create({"name": "Other builder"})
        user = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Other", "login": "other@swd.test", "company_id": other.id, "company_ids": [Command.set(other.ids)],
            "group_ids": [Command.set([self.env.ref("base.group_user").id, self.env.ref("swd_base.group_swd_manager").id])]})
        for model in ("swd.contract", "swd.contract.line", "swd.change.order", "swd.milestone", "swd.adjustment",
                      "swd.payment.allocation", "swd.document.version", "swd.cost.entry"):
            self.assertFalse(self.env[model].with_user(user).search_count([]), model)

    def test_client_chooses_email_on_portal(self):
        self.authenticate("robert.pierce@client.test", "owner_test_1")
        partner = self.env["res.users"].search([("login", "=", "robert.pierce@client.test")]).partner_id
        url = f"/my/swd/{self.project.id}/email-preference"
        self.url_open(url, data={"csrf_token": self._csrf()})
        self.assertFalse(partner.x_swd_email_docs)
        self.url_open(url, data={"csrf_token": self._csrf(), "email_docs": "1"})
        self.assertTrue(partner.x_swd_email_docs)

    def test_catalog_fills_an_opening(self):
        product = self.env["product.product"].search([("default_code", "=", "AIS-SH34")], limit=1)
        opening = self.env["swd.opening"].new({"x_code": "Z1", "x_project_id": self.project.id, "x_product_id": product.id})
        opening._onchange_x_product_id()
        self.assertEqual((opening.x_system, opening.x_approval_ref, opening.x_unit_cost), ("AIS-SH34", "FL-DEMO-1004", 1180.0))

    def test_reports_render_html(self):
        report = self.env["ir.actions.report"]
        contract = self.project.x_contract_ids[:1]
        invoice = self.project.x_invoice_ids.filtered(lambda m: m.state == "posted")[:1]
        payment = self.project.x_payment_ids[:1]
        cases = [
            ("swd_contract.report_swd_contract", contract), ("swd_contract.report_swd_change_order", self.project.x_change_order_ids[:1]),
            ("swd_contract.report_swd_payment_request", invoice), ("swd_contract.report_swd_payment_receipt", payment),
            ("swd_contract.report_swd_statement", self.project), ("swd_contract.report_swd_financial_summary", self.project),
            ("swd_operations.report_swd_profitability", self.project), ("swd_operations.report_swd_completion", self.project),
            ("swd_contract.report_swd_estimate", self.env["sale.order"].search([("x_is_estimate", "=", True)])),
            ("swd_operations.report_swd_scope", self.project), ("swd_operations.report_swd_labor", self.project.x_labor_ids),
        ]
        for name, records in cases:
            html, _fmt = report._render_qweb_html(name, records.ids)
            self.assertTrue(html, name)

    def test_portal_spanish_us(self):
        self.owner.lang = "es_US"
        self.authenticate("robert.pierce@client.test", "owner_test_1")
        body = self.url_open(f"/my/swd/{self.project.id}/payments").text
        self.assertIn("Total pagado", body)

    def test_admin_sees_own_showcase_in_portal(self):
        """The Administrator is the client of the showcase file: the portal is reviewable without switching users."""
        showcase = self.env["project.project"].search([("name", "=like", "1 Demo Lane%")])
        self.authenticate("admin", "admin")
        self.assertEqual(self.url_open(f"/my/swd/{showcase.id}").status_code, 200)
        self.assertEqual(self.url_open(f"/my/swd/{showcase.id}/orders").status_code, 200)
        # De los proyectos ajenos la oficina no ve el portal: va a la ficha interna.
        other = self.url_open(f"/my/swd/{self.project.id}", allow_redirects=False)
        self.assertEqual(other.status_code, 303)
        self.assertIn("/odoo/", other.headers["Location"])
        fin = showcase._swd_financials()
        self.assertAlmostEqual(fin["current"], 69700.00, places=2)
        self.assertAlmostEqual(fin["applied"], 30500.00, places=2)
        self.assertAlmostEqual(fin["invoice_balance"], 23200.00, places=2)
