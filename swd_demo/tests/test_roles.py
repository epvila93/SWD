from lxml import etree

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged

FORMS = [
    ("project.project", "swd_base.action_swd_project"), ("swd.contract", "swd_contract.action_swd_contract"),
    ("swd.change.order", "swd_contract.action_swd_change_order"), ("sale.order", "swd_contract.action_swd_estimate"),
    ("swd.opening", "swd_operations.action_swd_opening"), ("swd.permit", "swd_operations.action_swd_permit"),
    ("purchase.order", "swd_operations.action_swd_purchase"), ("account.move", "swd_contract.action_swd_invoice"),
    ("account.payment", "swd_contract.action_swd_payment"), ("swd.client.note", "swd_operations.action_swd_client_note"),
]
ROLES = ("sales", "accounting", "site", "installer", "purchasing")


@tagged("post_install", "-at_install", "swd")
class TestRoles(TransactionCase):
    """Cada rol abre los formularios de su menú: un campo sin permiso impide abrir la pantalla entera."""

    def _specification(self, node):
        """Los mismos campos que pide el navegador, incluidas las columnas de cada lista."""
        result = {}
        for field in node.iterdescendants("field"):
            if next((p for p in field.iterancestors() if p is node or p.tag == "field"), None) is not node:
                continue
            lists = [child for child in field if child.tag in ("list", "kanban")]
            result[field.get("name")] = {"fields": self._specification(lists[0])} if lists else {}
        return result

    def _open_form(self, model, action, record):
        view_id = dict((mode, view) for view, mode in self.env.ref(action).views).get("form")
        arch = etree.fromstring(model.get_view(view_id, "form")["arch"])
        self.env.invalidate_all()
        return record.web_read(self._specification(arch))

    def test_every_role_opens_its_forms(self):
        for role in ROLES:
            user = self.env["res.users"].search([("login", "=", f"{role}@swd.test")])
            for name, action in FORMS:
                model = self.env[name].with_user(user)
                record = model.search([], limit=1) if model.has_access("read") else model
                if record:
                    with self.subTest(role=role, model=name):
                        self.assertTrue(self._open_form(model, action, record))

    def test_site_and_crew_never_read_money(self):
        project = self.env["project.project"].search([("x_is_swd", "=", True)], limit=1)
        for role in ("site", "installer", "purchasing"):
            user = self.env["res.users"].search([("login", "=", f"{role}@swd.test")])
            for field in ("x_fin_current", "x_fin_contract_balance", "x_profit_projected"):
                with self.subTest(role=role, field=field), self.assertRaises(AccessError):
                    project.with_user(user).read([field])
