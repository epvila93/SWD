from odoo import Command

DEMO_PASSWORD = "swd2026"
SIGNING_ROLES = ("owner",)


def florida_state(env):
    return env["res.country.state"].search(
        [("country_id", "=", env.ref("base.us").id), ("code", "=", "FL")], limit=1
    )


def create_portal_user(env, partner, login):
    """Portal login for a contact; project access is granted separately per project."""
    existing = env["res.users"].with_context(active_test=False).search([("login", "=", login)], limit=1)
    if existing:
        return existing
    return env["res.users"].with_context(no_reset_password=True).create({
        "name": partner.name, "login": login, "email": login, "partner_id": partner.id,
        "password": DEMO_PASSWORD, "group_ids": [Command.set([env.ref("base.group_portal").id])],
    })


def grant_portal(project, partner, login, role):
    """Authorize one contact on one project; only owners sign in the test data."""
    env = project.env
    create_portal_user(env, partner, login)
    return env["swd.portal.access"].create({
        "x_project_id": project.id, "x_partner_id": partner.id, "x_role": role,
        "x_can_sign": role in SIGNING_ROLES, "x_can_view_financials": True,
    })
