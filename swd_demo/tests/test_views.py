from datetime import date

from lxml import etree

from odoo.tests import TransactionCase, tagged
from odoo.tools.safe_eval import safe_eval

ROLES = ("admin", "sales@swd.test", "accounting@swd.test", "site@swd.test", "installer@swd.test", "purchasing@swd.test")
MULTI = ("list", "kanban", "calendar", "activity", "pivot", "graph")


@tagged("post_install", "-at_install", "swd")
class TestViews(TransactionCase):
    """Cada rol abre todas las vistas de sus menús y todos los filtros devuelven algo sin fallar."""

    def _actions(self):
        """Las acciones propias que cuelgan de un menú de Construction."""
        menus = self.env["ir.ui.menu"].search([("id", "child_of", self.env.ref("swd_base.menu_swd_root").id)])
        actions = [menu.action for menu in menus if menu.action and menu.action._name == "ir.actions.act_window"]
        return [action for action in actions if action.target != "new"]

    def _fields(self, arch):
        names = [field.get("name") for field in arch.iter("field")
                 if not any(parent.tag == "field" for parent in field.iterancestors())]
        return {name: {} for name in names}

    def _domain(self, action):
        return safe_eval(action.domain or "[]", {"uid": self.env.uid})

    def test_every_role_opens_every_view(self):
        for login in ROLES:
            user = self.env["res.users"].search([("login", "=", login)])
            for action in self._actions():
                model = self.env[action.res_model].with_user(user)
                if model.has_access("read"):
                    self._open_views(login, model, action)

    def _open_views(self, login, model, action):
        views = [(view_id, mode) for view_id, mode in action.views if mode in MULTI]
        for view_id, mode in views:
            with self.subTest(role=login, action=action.name, view=mode):
                arch = etree.fromstring(model.get_view(view_id, mode)["arch"])
                self.env.invalidate_all()
                self.assertEqual(arch.tag, mode)
                model.web_search_read(self._domain(action), self._fields(arch), limit=5)

    def test_every_filter_runs(self):
        for action in self._actions():
            model = self.env[action.res_model]
            arch = etree.fromstring(model.get_view(action.search_view_id.id, "search")["arch"])
            for node in arch.iter("filter"):
                with self.subTest(action=action.name, filter=node.get("name")):
                    self._run_filter(model, self._domain(action), node)

    def _run_filter(self, model, base, node):
        values = {"uid": self.env.uid, "context_today": date.today}
        domain = safe_eval(node.get("domain") or "[]", values)
        group = safe_eval(node.get("context") or "{}", values).get("group_by")
        model.search_count(base + domain)
        # El filtro estándar de propiedades de contactos lo resuelve el navegador, no el servidor.
        if group and model._fields[group.split(":")[0]].type != "properties":
            model.formatted_read_group(base, [group], ["__count"])
        if node.get("date"):
            self.assertIn(model._fields[node.get("date")].type, ("date", "datetime"))
