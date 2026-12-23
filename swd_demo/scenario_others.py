"""Smaller fictitious files: a 40/40/20 window job, a condo under HOA review, three estimates and a service call."""

from odoo import Command

from . import scenario_gallery
from .builder import DemoBuilder
from .hooks_common import florida_state, grant_portal

DEP_DEL_FIN = [
    ("Deposit at signing (40%)", 40, "signing", "Released upon contract execution", 0),
    ("Product delivery (40%)", 40, "delivery", "Triggers on actual delivery to the site", 0),
    ("Completion (20%)", 20, "completion", "Installation complete and inspection approved", 0),
]
CONDO = [
    ("Deposit — association approval and ordering (50%)", 50, "signing", "Released upon signature", 0),
    ("Delivery and installation start (35%)", 35, "installation_start", "Installation starts in the unit", 0),
    ("Final inspection (15%)", 15, "inspection", "Final inspection approved", 0),
]


def build(env, parties, users):
    _thornfield(env, users)
    _playa_serena(env, users)
    _estimates(env)
    _unit_service(env, parties, users)


def _new_file(env, partner, address, vals):
    street, city, unit, kind = address
    prop = env["swd.property"].create({"x_partner_id": partner.id, "x_street": street, "x_city": city, "x_unit": unit,
                                       "x_state_id": florida_state(env).id, "x_property_type": kind})
    return env["project.project"].create(dict(vals, x_is_swd=True, partner_id=partner.id, x_property_id=prop.id))


def _thornfield(env, users):
    """A02/A03/A06/A12: 40/40/20 on $20,000, approved +$3,000, draft +$1,500, advance and financing pending."""
    client = env["res.partner"].create({"name": "Paul Navarro", "email": "paul.navarro@client.test", "x_swd_role": "client"})
    project = _new_file(env, client, ("5 Thornfield Drive", "Jupiter", "", "house"), {
        "name": "5 Thornfield Drive — Windows and doors", "x_project_type": "supply_install",
        "x_physical_status": "in_progress", "user_id": users["site@swd.test"].id, "x_start_date": "2026-10-01"})
    builder = DemoBuilder(env, project)
    builder.contract({"key": "base", "title": "Windows and doors — supply and installation", "type": "main",
                      "date": "2026-10-01", "milestones": DEP_DEL_FIN,
                      "lines": [("Impact windows and doors — 9 openings", "Estimate EST-0102", 20000.00, "product")]})
    builder.contract({"key": "permit", "title": "Permit fee", "type": "additional", "date": "2026-10-01",
                      "milestones": [("Single payment", 100, "signing", "Reimbursement of the city fee", 0)],
                      "lines": [("City permit fee reimbursement", "", 1250.00, "permits")]})
    builder.change_order({"key": "wp", "contract": "base", "title": "Additional waterproofing at sills", "origin": "site",
                          "date": "2026-10-20", "signed": "2026-10-21", "state": "approved",
                          "reason": "Sills required a full waterproofing system after removal.",
                          "lines": [("Waterproofing system at 9 sills", 3000.00)],
                          "milestones": [("50% deposit", 50, "signing", "Upon approval", 0),
                                         ("50% on completion", 50, "completion", "Upon completion", 0)]})
    builder.change_order({"key": "dw", "contract": "base", "title": "Drywall repair and skylight closure (proposal)",
                          "origin": "owner", "date": "2026-12-10", "state": "draft", "reason": "Pending owner decision.",
                          "lines": [("Drywall repairs and closing an existing skylight", 1500.00)]})
    builder.pay({"date": "2026-10-02", "method": "check", "memo": "Check #2201",
                 "items": [("base", 0, 8000.00), ("permit", 0, 1250.00)]})
    builder.advance({"date": "2026-10-22", "method": "zelle", "memo": "ZL-8812", "amount": 1500.00, "items": [("wp", 0, 1500.00)]})
    builder.condition("base", 1, "2026-12-14")
    builder.invoice([(builder.milestone("base", 1), 8000.00)], "2026-12-18", due_date="2027-01-17")
    builder.raw_payment({"date": "2026-12-16", "method": "financing", "memo": "Financing approval FIN-DEMO-77",
                         "amount": 6000.00, "cash_state": "pending"})
    grant_portal(project, client, "paul.navarro@client.test", role="owner")


def _playa_serena(env, users):
    """Condo: association review, NOA, submittal revisions and a product change awaiting signature."""
    hoa = env["res.partner"].create({"name": "Playa Serena Condominium Association (demo)", "is_company": True,
                                     "x_swd_role": "association"})
    owner = env["res.partner"].create({"name": "Maria Alvarado", "email": "maria.alvarado@client.test", "x_swd_role": "client"})
    project = _new_file(env, owner, ("4100 Ocean Drive", "Singer Island", "Unit 1203", "condo"), {
        "name": "Playa Serena 1203 — Impact windows", "x_project_type": "condo", "x_physical_status": "preparation",
        "user_id": users["site@swd.test"].id,
        "x_status_note": "Waiting for the association engineer review of the sliding door system."})
    project.x_property_id.x_association_id = hoa
    builder = DemoBuilder(env, project)
    builder.contract({"key": "main", "title": "Condo unit impact windows and sliding door", "type": "main",
                      "date": "2026-11-02", "milestones": CONDO,
                      "lines": [("Impact windows W01–W05 and sliding door D01", "Quote Q-2040", 36400.00, "product")]})
    builder.pay({"date": "2026-11-03", "method": "wire", "memo": "BNK-55120", "items": [("main", 0, 18200.00)]})
    builder.change_order({"key": "d01", "contract": "main", "title": "Product change — D01 sliding door system",
                          "origin": "engineering", "date": "2026-12-12", "state": "sent", "days": 10,
                          "reason": "The association engineer approved a heavier sliding door system for D01.",
                          "lines": [("Upgrade D01 to heavy-duty impact slider (approved system)", 2950.00)],
                          "milestones": [("100% with delivery", 100, "delivery", "Billed with product delivery", 0)]})
    _condo_openings(env, project, builder.contracts["main"])
    _condo_permits(env, project, hoa)
    grant_portal(project, owner, "maria.alvarado@client.test", role="owner")


def _condo_openings(env, project, contract):
    rows = [("W01", "Living", "verified"), ("W02", "Living", "approved"), ("W03", "Bedroom", "approved"),
            ("W04", "Bedroom", "verified"), ("W05", "Kitchen", "to_measure"), ("D01", "Balcony slider", "verified")]
    for code, location, state in rows:
        env["swd.opening"].create({"x_code": code, "x_project_id": project.id, "x_contract_id": contract.id,
                                   "x_location": location, "x_state": state, "x_system": "AIS-SH34" if code[0] == "W" else "AIS-SGD20",
                                   "x_width_estimated": 36.0, "x_height_estimated": 60.0, "x_approval_ref": "FL-DEMO-2001"})


def _condo_permits(env, project, hoa):
    review = env["swd.permit"].create({"x_name": "Association window and door approval", "x_kind": "hoa",
                                       "x_project_id": project.id, "x_authority": hoa.name, "x_state": "corrections",
                                       "x_next_action": "Resubmit D01 with approved system"})
    review.x_response = "Windows accepted; sliding door system rejected."
    review.action_submit()
    env["swd.permit"].create({"x_name": "Pressure calculations", "x_kind": "pressure", "x_project_id": project.id,
                              "x_state": "submitted", "x_authority": "Engineer of record"})
    env["swd.permit"].create({"x_name": "Building permit", "x_kind": "building", "x_project_id": project.id,
                              "x_state": "draft", "x_next_action": "File after association approval"})


def _estimates(env):
    """Tres estimados: uno enviado sin proyecto, uno aprobado listo para convertir y un borrador."""
    seller = env["res.users"].search([("login", "=", "sales@swd.test")], limit=1)
    _harbor_estimate(env, seller)
    _navarro_estimate(env, seller)
    client = env["res.partner"].create({"name": "Linda Brooks", "email": "linda.brooks@client.test", "x_swd_role": "client"})
    _estimate(env, seller, client, "Front entry door replacement", [("E01", "Impact entry door, single leaf 40 x 85", 1, 4150.00),
                                                                   ("", "Removal, installation and waterproofing", 1, 1600.00)])


def _estimate(env, seller, client, title, rows, **vals):
    """rows: (marca, texto, cantidad, precio). El vendedor es la oficina de ventas, no quien carga la demo."""
    work = env.ref("swd_contract.product_swd_work")
    return env["sale.order"].create({
        "x_is_estimate": True, "partner_id": client.id, "x_title": title, "user_id": seller.id, "validity_date": "2027-01-31",
        "order_line": [Command.create({"product_id": work.id, "x_opening_ref": ref, "name": name, "product_uom_qty": qty,
                                       "price_unit": price}) for ref, name, qty, price in rows], **vals})


def _harbor_estimate(env, seller):
    """Una opción escrita como nota nunca se suma al precio."""
    lang = "es_US" if env["res.lang"]._lang_get("es_US") else "en_US"
    client = env["res.partner"].create({"name": "Bayline Investments, LLC", "is_company": True, "x_swd_role": "client",
                                        "email": "ana.ruiz@client.test", "lang": lang})
    prop = env["swd.property"].create({"x_partner_id": client.id, "x_street": "2180 Old Harbor Blvd", "x_city": "Ocean Ridge",
                                       "x_state_id": florida_state(env).id, "x_property_type": "multifamily"})
    order = _estimate(env, seller, client, "Old Harbor Duplex — Impact windows", [
        ("W01", "Living · single hung 36 x 60", 4, 1850.00), ("D01", "Patio · slider 96 x 80", 1, 7400.00),
        ("", "Installation, waterproofing and permit", 1, 9500.00),
    ], x_property_id=prop.id, x_template_id=env.ref("swd_contract.terms_template_404020").id)
    order.write({"order_line": [Command.create({
        "display_type": "line_note", "name": "Option (not included): low-E glass upgrade, $320.00 per unit"})]})
    order.action_swd_mark_sent()


def _navarro_estimate(env, seller):
    """Trabajo nuevo para un proyecto abierto: aprobado, falta convertirlo en orden de cambio."""
    project = env["project.project"].search([("name", "=like", "5 Thornfield Drive%")], limit=1)
    order = _estimate(env, seller, project.partner_id, "Patio cover repair", [
        ("", "Remove damaged panels and dispose", 1, 900.00), ("", "New insulated panels, 180 sf", 180, 14.00),
        ("", "Carpenter", 2, 640.00),
    ], x_project_id=project.id, x_property_id=project.x_property_id.id, x_fee_percent=15.0)
    order.action_swd_mark_sent()
    order.action_confirm()


def _unit_service(env, parties, users):
    """A01: the same client owns a second property with its own file and balance."""
    project = _new_file(env, parties["holding"], ("2350 Ocean Blvd", "Palm Shores", "Unit 4B", "condo"), {
        "name": "Unit 4B — Leak repair", "x_project_type": "repair", "x_physical_status": "completed",
        "user_id": users["site@swd.test"].id})
    builder = DemoBuilder(env, project)
    builder.contract({"key": "repair", "title": "Leak repair at balcony door", "type": "main", "date": "2026-10-20",
                      "milestones": [("Upon completion", 100, "completion", "Upon completion", 0)],
                      "lines": [("Re-seal balcony door and replace sill pan", "", 1850.00, "installation")]})
    builder.condition("repair", 0, "2026-11-10")
    builder.invoice([(builder.milestone("repair", 0), 1850.00)], "2026-11-12")
    grant_portal(project, parties["owner"], "robert.pierce@client.test", role="owner")
    scenario_gallery.build(env, project, parties["owner"])
