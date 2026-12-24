import base64

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "swd")
class TestPortalAccess(HttpCase):
    """A18/A24: authorization is enforced on the server, even with direct IDs and links."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.client_a = cls._portal_partner("client_a")
        cls.client_b = cls._portal_partner("client_b")
        cls.project_a = cls._project(cls.client_a)
        cls.project_b = cls._project(cls.client_b)
        cls.private_b = cls.env["ir.attachment"].create({
            "name": "b.pdf", "datas": base64.b64encode(b"%PDF-1.4 test"), "x_swd_project_id": cls.project_b.id,
            "x_swd_published": True,
        })
        cls.internal_a = cls.env["ir.attachment"].create({
            "name": "costs.pdf", "datas": base64.b64encode(b"%PDF-1.4 costs"), "x_swd_project_id": cls.project_a.id,
            "x_swd_published": False,
        })

    @classmethod
    def _portal_partner(cls, login):
        user = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": login, "login": login, "password": login + "_pwd1",
            "group_ids": [Command.set([cls.env.ref("base.group_portal").id])],
        })
        return user.partner_id

    @classmethod
    def _project(cls, partner):
        project = cls.env["project.project"].create({"name": f"File {partner.name}", "x_is_swd": True, "partner_id": partner.id})
        cls.env["swd.portal.access"].create({"x_project_id": project.id, "x_partner_id": partner.id})
        return project

    def test_a18_other_project_is_not_found(self):
        self.authenticate("client_a", "client_a_pwd1")
        response = self.url_open(f"/my/swd/{self.project_b.id}")
        self.assertEqual(response.status_code, 404)

    def test_office_opens_the_client_link(self):
        """La oficina recibe copia del correo: su enlace lleva a la ficha del proyecto."""
        self.authenticate("admin", "admin")
        for path in ("", "/contracts", "/payments"):
            page = self.url_open(f"/my/swd/{self.project_a.id}{path}", allow_redirects=False)
            self.assertEqual(page.status_code, 303, path)
            self.assertIn(f"/{self.project_a.id}", page.headers["Location"])

    def test_a18_other_project_file_is_not_found(self):
        self.authenticate("client_a", "client_a_pwd1")
        response = self.url_open(f"/my/swd/{self.project_a.id}/file/{self.private_b.id}")
        self.assertEqual(response.status_code, 404)

    def test_unpublished_file_is_not_served(self):
        self.authenticate("client_a", "client_a_pwd1")
        response = self.url_open(f"/my/swd/{self.project_a.id}/file/{self.internal_a.id}")
        self.assertEqual(response.status_code, 404)

    def test_own_project_renders(self):
        self.authenticate("client_a", "client_a_pwd1")
        response = self.url_open(f"/my/swd/{self.project_a.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"swd-portal", response.content)

    def test_every_page_renders(self):
        """Cada página abre con y sin datos: un error de plantilla no se ve al instalar."""
        self.env["swd.opening"].create([
            {"x_project_id": self.project_a.id, "x_location": "Kitchen", "x_portal_visible": True, **values}
            for values in (
                {"x_code": "W1", "x_size_label": '69" × 80"', "x_configuration": "XO"},
                {"x_code": "W2", "x_size_label": "to confirm"},
            )
        ])
        for login, project in (("client_a", self.project_a), ("client_b", self.project_b)):
            self.authenticate(login, f"{login}_pwd1")
            for page in ("", "/contracts", "/orders", "/payments", "/schedule", "/progress", "/documents", "/contact"):
                with self.subTest(login=login, page=page):
                    self.assertEqual(self.url_open(f"/my/swd/{project.id}{page}").status_code, 200)

    def test_revoked_access_is_denied(self):
        self.env["swd.portal.access"].search([("x_project_id", "=", self.project_a.id)]).action_revoke()
        self.authenticate("client_a", "client_a_pwd1")
        response = self.url_open(f"/my/swd/{self.project_a.id}")
        self.assertEqual(response.status_code, 404)

    def test_portal_user_has_no_model_access(self):
        user = self.env["res.users"].search([("login", "=", "client_a")])
        self.assertFalse(self.env["swd.contract"].with_user(user).has_access("read"))
