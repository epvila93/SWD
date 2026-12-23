import base64
import logging

from odoo import Command
from odoo.tools.misc import file_open

from . import scenario_admin, scenario_catalog, scenario_others, scenario_sandpiper_build
from .hooks_common import DEMO_PASSWORD, florida_state

_logger = logging.getLogger(__name__)

INTERNAL_USERS = [
    ("Sales Office", "sales@swd.test", "swd_base.group_swd_sales"),
    ("Accounting Office", "accounting@swd.test", "swd_base.group_swd_accounting"),
    ("Site Manager", "site@swd.test", "swd_base.group_swd_site_manager"),
    ("Installer Crew", "installer@swd.test", "swd_base.group_swd_installer"),
    ("Purchasing Office", "purchasing@swd.test", "swd_base.group_swd_purchasing"),
]


def post_init_hook(env):
    """Build fictitious test data with the real business logic; never install in production."""
    env = env(context=dict(env.context, tracking_disable=True, mail_notrack=True, swd_skip_compliance=True, swd_skip_pdf=True))
    _setup_company(env)
    _ensure_chart(env)
    users = _create_internal_users(env)
    parties = _create_parties(env)
    _create_compliance(env)
    scenario_catalog.build(env, parties["maker"])
    scenario_sandpiper_build.build(env, parties, users)
    scenario_others.build(env, parties, users)
    scenario_admin.build(env, users, parties["maker"])
    # Se activa al final para que la carga no deje correos en cola.
    parties["owner"].x_swd_email_docs = True
    _logger.info("SWD demo data loaded.")


def _setup_company(env):
    company = env.company
    company.write({
        "name": "SF Window and Door Supply Corp.",
        "street": "1200 Demo Industrial Way",
        "city": "West Palm Beach",
        "zip": "33401",
        "country_id": env.ref("base.us").id,
        "state_id": florida_state(env).id,
        "phone": "(561) 555-0100",
        "email": "office@swd.test",
        "logo": _demo_logo(),
        "x_swd_short_name": "SWD",
        "x_swd_signer_name": "Office Manager (demo)",
        "x_swd_bank_name": "Demo National Bank",
        "x_swd_bank_routing": "000000001",
        "x_swd_bank_account": "000012345678",
        "x_swd_fraud_phone": "(561) 555-0100",
    })


def _demo_logo():
    """Marca provisional: sin ella el acceso y los correos muestran el logo de muestra de Odoo."""
    with file_open("swd_base/static/description/icon.png", "rb") as icon:
        return base64.b64encode(icon.read())


def _ensure_chart(env):
    """Invoices need accounts; load the generic chart when no localization did it."""
    if env.company.chart_template:
        return
    env["account.chart.template"].try_loading("generic_coa", env.company, install_demo=False)


def _create_internal_users(env):
    users = {}
    for name, login, group in INTERNAL_USERS:
        users[login] = env["res.users"].create({
            "name": name, "login": login, "email": login, "password": DEMO_PASSWORD,
            "group_ids": [Command.link(env.ref(group).id)],
        })
    users["admin"] = env.ref("base.user_admin")
    return users


def _partner(env, vals):
    return env["res.partner"].create(vals)


def _create_parties(env):
    contractor = _partner(env, {"name": "Coastal Build & Associates, Co.", "is_company": True, "x_swd_role": "contractor",
                                "x_swd_licenses": "CGC-0000001 · CFC-0000002 (demo)", "phone": "(561) 555-0142"})
    maker = _partner(env, {"name": "Atlantic Impact Systems, LLC", "is_company": True, "x_swd_role": "supplier"})
    holding = _partner(env, {"name": "SP19 Holdings, LLC", "is_company": True, "x_swd_role": "client",
                             "email": "office@sp19holdings.test", "lang": "en_US"})
    return {
        "contractor": contractor,
        "maker": maker,
        "holding": holding,
        "owner": _partner(env, {"name": "Robert Pierce", "parent_id": holding.id, "x_swd_role": "client",
                                "email": "robert.pierce@client.test"}),
        "rep": _partner(env, {"name": "James Whitmore", "parent_id": holding.id, "x_swd_role": "representative",
                              "email": "james.whitmore@client.test"}),
        "engineer": _partner(env, {"name": "Seaboard Structural Engineering (demo)", "is_company": True,
                                   "x_swd_role": "engineer"}),
        "subcontractor": _partner(env, {"name": "Palm Stucco Crew (demo)", "is_company": True,
                                        "x_swd_role": "subcontractor"}),
        "store": _partner(env, {"name": "Home Improvement Store (demo)", "is_company": True, "x_swd_role": "supplier"}),
    }


def _create_compliance(env):
    docs = [
        ("General liability insurance", "insurance", "GL-DEMO-001", "2027-03-01", True),
        ("Workers' compensation exemption", "exemption", "WC-DEMO-002", "2027-01-31", False),
        ("Contractor license", "license", "LIC-DEMO-003", "2027-08-31", False),
        ("Umbrella liability", "insurance", "UMB-DEMO-004", "2026-12-02", False),
    ]
    for name, kind, ref, date, portal in docs:
        env["swd.compliance.doc"].create({
            "x_name": name, "x_kind": kind, "x_reference": ref, "x_expiration_date": date,
            "x_portal_visible": portal, "x_required_for_contracts": kind != "insurance" or portal,
        })
