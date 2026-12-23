import re

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, new_test_user, tagged

WINDOW_NOTE = "Please call before the delivery"


@tagged("post_install", "-at_install", "swd")
class TestClientNotes(HttpCase):
    """El cliente deja notas solo sobre lo que puede ver, y solo lee las suyas y sus respuestas."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.client = cls._portal_partner("note_client")
        cls.viewer = cls._portal_partner("note_viewer")
        cls.project, cls.other = (cls.env["project.project"].create(
            {"name": name, "x_is_swd": True, "partner_id": cls.client.id}) for name in ("Note file", "Other file"))
        cls.access = cls.env["swd.portal.access"].create({"x_project_id": cls.project.id, "x_partner_id": cls.client.id})
        cls.env["swd.portal.access"].create(
            {"x_project_id": cls.project.id, "x_partner_id": cls.viewer.id, "x_can_view_financials": False})
        cls.window, cls.hidden, cls.foreign = (cls.env["swd.opening"].create(
            {"x_code": code, "x_location": "Kitchen", "x_project_id": project.id, "x_portal_visible": visible})
            for code, project, visible in (("W1", cls.project, True), ("W2", cls.project, False), ("W3", cls.other, True)))
        cls.contract = cls.env["swd.contract"].create({
            "x_project_id": cls.project.id, "x_title": "Fence",
            "x_line_ids": [Command.create({"x_name": "Fence", "x_price_unit": 100.0})],
            "x_milestone_ids": [Command.create({"x_name": "Single payment", "x_percent": 100.0})],
        })
        cls.contract.action_send()

    @classmethod
    def _portal_partner(cls, login):
        user = new_test_user(cls.env, login=login, password=f"{login}_pwd1", groups="base.group_portal")
        user.partner_id.email = f"{login}@client.test"
        return user.partner_id

    def _post(self, login, kind, record, body=WINDOW_NOTE):
        self.authenticate(login, f"{login}_pwd1")
        page = self.url_open(f"/my/swd/{self.project.id}/contact").text
        token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        return self.url_open(f"/my/swd/{self.project.id}/note",
                             data={"csrf_token": token, "kind": kind, "record_id": record, "body": body})

    def _notes(self):
        self.env.invalidate_all()
        return self.env["swd.client.note"].search([("x_project_id", "=", self.project.id)])

    def test_note_reaches_the_office_and_the_reply_returns(self):
        page = self._post("note_client", "opening", self.window.id)
        self.assertEqual(page.status_code, 200)
        self.assertIn(WINDOW_NOTE, page.text)
        note = self._notes()
        self.assertEqual((note.x_partner_id, note.x_kind, note.x_subject, note.x_state),
                         (self.client, "opening", "W1 — Kitchen", "open"))
        note.x_reply = "We will call you"
        self.assertNotIn("We will call you", self.url_open(f"/my/swd/{self.project.id}/schedule").text)
        note.action_reply()
        self.assertIn("We will call you", self.url_open(f"/my/swd/{self.project.id}/schedule").text)

    def test_note_on_contract_and_project(self):
        self.assertIn("About the gate", self._post("note_client", "contract", self.contract.id, "About the gate").text)
        self.assertIn("About the job", self._post("note_client", "project", self.project.id, "About the job").text)
        history = " ".join(self.project.message_ids.mapped("body"))
        self.assertIn("About the job", history)
        self.assertNotIn("About the gate", history)

    def test_only_what_the_client_can_see(self):
        for kind, record in (("opening", self.hidden.id), ("opening", self.foreign.id), ("project", self.other.id),
                             ("contract", 0), ("cost", 1), ("opening", "x")):
            with self.subTest(kind=kind, record=record):
                self.assertEqual(self._post("note_client", kind, record).status_code, 404)
        self.assertEqual(self._post("note_viewer", "contract", self.contract.id).status_code, 403)
        self.assertFalse(self._notes())

    def test_note_is_plain_text(self):
        page = self._post("note_client", "project", self.project.id, "<script>alert(1)</script>")
        self.assertNotIn("<script>alert(1)", page.text)
        self._post("note_client", "project", self.project.id, "   ")
        self.assertEqual(len(self._notes()), 1)

    def test_office_answers_but_never_edits_the_client(self):
        note = self.env["swd.client.note"]._swd_create_from_client(self.contract, "contract", self.client, "Original")
        with self.assertRaises(UserError):
            note.x_body = "Changed"
        with self.assertRaises(UserError):
            note.action_reply()
        note.write({"x_reply": "Done"})
        note.action_reply()
        with self.assertRaises(UserError):
            note.x_reply = "Another"

    def test_reply_is_emailed_only_if_wanted(self):
        for wanted in (False, True):
            self.client.x_swd_email_docs = wanted
            note = self.env["swd.client.note"]._swd_create_from_client(self.window, "opening", self.client, "Hi")
            note.x_reply = "Hello"
            before = self.env["mail.mail"].search_count([])
            note.action_reply()
            self.assertEqual(self.env["mail.mail"].search_count([]) - before, int(wanted))

    def test_site_team_does_not_read_financial_notes(self):
        site = new_test_user(self.env, login="note_site", groups="swd_base.group_swd_site_manager")
        notes = self.env["swd.client.note"]
        money = notes._swd_create_from_client(self.contract, "contract", self.client, "Price")
        work = notes._swd_create_from_client(self.window, "opening", self.client, "Color")
        self.assertEqual(notes.with_user(site).search([("x_project_id", "=", self.project.id)]), work)
        with self.assertRaises(AccessError):
            money.with_user(site).read(["x_body"])
        work.with_user(site).write({"x_reply": "Black"})
        work.with_user(site).action_reply()
        self.assertEqual(work.x_reply_user_id, site)
