"""Showcase file whose client is the Administrator, so the portal can be reviewed without switching users."""

from odoo import Command

from .builder import DemoBuilder, receive_partial
from .hooks_common import florida_state, grant_portal

MAIN = {
    "key": "main", "title": "Impact windows and doors — full home", "type": "main", "date": "2026-09-01",
    "duration": "45 business days from permit issuance",
    "milestones": [
        ("Deposit at signing (40%)", 40, "signing", "Released upon contract execution", 0),
        ("Product delivery (40%)", 40, "delivery", "Triggers on actual delivery to the site, not a calendar date", 0),
        ("Completion (20%)", 20, "inspection", "Final inspection approved and punch list completed", 0),
    ],
    "lines": [
        ("Impact windows — 10 openings", "Supplier quote Q-3001", 32000.00, "product"),
        ("Impact sliding doors — 2 openings", "Supplier quote Q-3001", 14000.00, "product"),
        ("Removal, installation and waterproofing", "", 9500.00, "installation"),
        ("Permit and engineering", "", 2500.00, "permits"),
    ],
}
ENCLOSURE = {
    "key": "enclosure", "title": "Screen enclosure", "type": "additional", "date": "2026-10-05",
    "milestones": [("Deposit (50%)", 50, "signing", "Released upon signature", 0),
                   ("Final payment (50%)", 50, "completion", "Enclosure installed", 0)],
    "lines": [("Pool screen enclosure — supply and installation", "", 9800.00, "installation")],
}
# Código, ubicación, sistema, configuración, medida, cantidad, estado final y costo unitario del fabricante.
OPENINGS = [
    ("W01", "Living room", "AIS-SH34", "OX", '36" × 60"', 2, "installed", 1180.00),
    ("W02", "Kitchen", "AIS-SH34", "OX", '30" × 48"', 1, "installed", 960.00),
    ("W03", "Master bedroom", "AIS-SH34", "OX", '36" × 60"', 2, "installed", 1180.00),
    ("W04", "Bedroom 2", "AIS-SH34", "OX", '36" × 60"', 2, "received", 1180.00),
    ("W05", "Bathrooms", "AIS-FX25", "Fixed", '24" × 36"', 3, "received", 640.00),
    ("D01", "Patio slider", "AIS-SGD20", "XO", '96" × 80"', 1, "received", 4850.00),
    ("D02", "Family room slider", "AIS-SGD20", "XXO", '144" × 96"', 1, "backorder", 7900.00),
]
TRADES = [
    ("Windows", 50, 60, "in_progress", "5 of 10 windows installed; the rest are on site."),
    ("Sliding doors", 25, 0, "on_hold", "Family room slider on backorder at the manufacturer."),
    ("Stucco and paint touch-ups", 15, 30, "in_progress", "Patching around installed openings."),
    ("Screen enclosure", 10, 0, "not_started", "Starts after the patio slider is installed."),
]


def build(env, users, maker):
    admin = env.ref("base.user_admin")
    project = _project(env, admin.partner_id, users)
    builder = DemoBuilder(env, project)
    builder.contract(MAIN)
    builder.contract(ENCLOSURE)
    _changes(builder)
    _money(builder)
    _site(env, builder, users, maker)
    grant_portal(project, admin.partner_id, admin.login, role="owner")
    return project


def _project(env, partner, users):
    prop = env["swd.property"].create({
        "x_partner_id": partner.id, "x_street": "1 Demo Lane", "x_city": "Boca Raton", "x_zip": "33432",
        "x_state_id": florida_state(env).id, "x_property_type": "house",
    })
    return env["project.project"].create({
        "name": "1 Demo Lane — Impact windows and doors", "x_is_swd": True, "x_short_name": "Demo Lane",
        "partner_id": partner.id, "x_property_id": prop.id, "x_project_type": "supply_install",
        "x_permit_authority": "City of Boca Raton (demo)", "x_start_date": "2026-09-01", "x_target_date": "2027-02-15",
        "x_physical_status": "in_progress", "user_id": users["site@swd.test"].id,
        "x_status_note": "Windows are being installed. The family room slider is on backorder; "
                         "the manufacturer's date is an estimate, not a guaranteed date.",
    })


def _changes(builder):
    builder.change_order({
        "key": "co1", "contract": "main", "title": "Stucco patch at removed shutters", "origin": "concealed",
        "date": "2026-10-20", "signed": "2026-10-21", "state": "approved", "days": 2,
        "reason": "Old shutter anchors left damaged stucco around four openings.",
        "lines": [("Patch and texture stucco around 4 openings", 2400.00)],
        "milestones": [("100% upon approval", 100, "signing", "Released upon signature", 0)],
    })
    builder.change_order({
        "key": "co2", "contract": "main", "title": "Upgrade to low-E glass in bedrooms", "origin": "owner",
        "date": "2026-12-12", "state": "sent", "days": 0,
        "reason": "Owner asked to upgrade the bedroom windows to low-E glass for heat control.",
        "lines": [("Low-E glass upgrade — 4 bedroom windows", 1750.00)],
        "milestones": [("100% with delivery", 100, "delivery", "Billed with the upgraded glass delivery", 0)],
    })
    credit = builder.env["swd.adjustment"].create({
        "x_contract_id": builder.contracts["enclosure"].id, "x_name": "Courtesy discount — repeat client",
        "x_amount": -500.00, "x_milestone_id": builder.milestone("enclosure", 1).id,
    })
    credit.action_approve()


def _money(builder):
    builder.pay({"date": "2026-09-02", "method": "wire", "memo": "BNK-70101", "items": [("main", 0, 23200.00)]})
    builder.pay({"date": "2026-10-06", "method": "check", "memo": "Check #3304",
                 "items": [("enclosure", 0, 4900.00), ("co1", 0, 2400.00)]})
    builder.condition("main", 1, "2026-12-10")
    builder.invoice([(builder.milestone("main", 1), 23200.00)], "2026-12-11", due_date="2026-12-30")


def _site(env, builder, users, maker):
    project = builder.project
    _openings(env, builder, maker)
    for seq, (name, weight, progress, status, note) in enumerate(TRADES):
        env["swd.trade.progress"].create({"x_project_id": project.id, "x_sequence": seq, "x_name": name,
                                          "x_weight": weight, "x_progress": progress, "x_status": status, "x_note": note})
    _permits(env, builder, users)
    _timeline(env, builder)


def _openings(env, builder, maker):
    """Las aberturas siguen el camino real: aprobadas → orden de compra → recepción → instalación."""
    project = builder.project
    openings = env["swd.opening"].create([{
        "x_code": code, "x_project_id": project.id, "x_contract_id": builder.contracts["main"].id,
        "x_location": location, "x_system": system, "x_configuration": config, "x_size_label": size,
        "x_quantity": qty, "x_state": "approved", "x_approval_ref": "FL-DEMO-3001", "x_frame_finish": "White",
        "x_glass": "Laminated impact glass", "x_manufacturer_id": maker.id,
        "x_unit_cost": cost, "x_unit_price": round(cost * 1.35, 2),
        "x_opening_type": "slider" if system == "AIS-SGD20" else "window",
    } for code, location, system, config, size, qty, _state, cost in OPENINGS])
    project.action_swd_create_purchase_orders()
    order = project.x_purchase_ids[:1]
    order.write({"x_external_ref": "Q-3001", "x_promised_date": "2026-11-20"})
    order.button_confirm()
    final = {row[0]: row[6] for row in OPENINGS}
    arrived = openings.filtered(lambda o: final[o.x_code] != "backorder")
    for picking in order.picking_ids:
        receive_partial(picking, arrived.mapped("x_purchase_line_id").ids)
    for opening in openings:
        state = final[opening.x_code]
        opening.write({"x_state": state, "x_chk_installation": state == "installed",
                       "x_expected_date": "2027-02-15" if state == "backorder" else False})


def _permits(env, builder, users):
    project = builder.project
    permit = env["swd.permit"].create({"x_name": "Window and door permit", "x_kind": "building", "x_project_id": project.id,
                                       "x_authority": "City of Boca Raton (demo)", "x_permit_number": "BR-26-1188",
                                       "x_state": "submitted", "x_request_date": "2026-09-05"})
    permit.x_evidence_ids = [Command.link(builder.document("Permit BR-26-1188 (approved)", "permit", "2026-09-20").id)]
    permit.action_approve()
    env["swd.permit"].create({"x_name": "HOA exterior color approval", "x_kind": "hoa", "x_project_id": project.id,
                              "x_authority": "Demo Lane HOA", "x_state": "submitted", "x_next_action": "Await board meeting"})
    env["swd.permit"].create({"x_name": "Final inspection", "x_kind": "inspection", "x_project_id": project.id,
                              "x_milestone_id": builder.milestone("main", 2).id, "x_state": "submitted"})
    env["swd.punch.item"].create({"x_project_id": project.id, "x_location": "Living room", "x_description": "Adjust window lock",
                                  "x_responsible_id": users["installer@swd.test"].id,
                                  "x_blocking_milestone_id": builder.milestone("main", 2).id})


def _timeline(env, builder):
    project = builder.project
    events = [("2026-09-01", "Contract signed", "milestone"), ("2026-09-20", "Permit approved by the city", "milestone"),
              ("2026-12-10", "Windows and patio slider delivered to site", "delivery"),
              ("2026-12-14", "Five windows installed", "photo"),
              ("2026-12-16", "Family room slider on backorder — new estimate requested", "blocker")]
    for date, title, kind in events:
        update = env["swd.project.update"].create({"x_project_id": project.id, "x_date": date, "x_title": title, "x_kind": kind})
        if kind in ("delivery", "photo"):
            update.x_photo_ids = [Command.link(builder.photo(title).id)]
        update.action_publish()
    for title, kind, date in (("Signed contract", "contract", "2026-09-01"), ("Product warranty", "warranty", "2026-12-10"),
                              ("Installation plans", "plan", "2026-09-10")):
        builder.document(title, kind, date)
