"""Build the "19 Sandpiper Curve" pilot file (fictitious names and figures)."""

from odoo import Command

from . import scenario_sandpiper as data
from .builder import DemoBuilder, receive_partial
from .hooks_common import florida_state, grant_portal


def build(env, parties, users):
    project = _project(env, parties, users)
    builder = DemoBuilder(env, project)
    for spec in data.CONTRACTS:
        builder.contract(spec, contractor=parties["contractor"])
    for spec in data.CREDITS:
        builder.credit(spec)
    for spec in data.CHANGE_ORDERS:
        builder.change_order(spec)
    for event in data.PAYMENTS:
        builder.pay(event)
    for key, index, date in data.OPEN_CONDITIONS:
        builder.condition(key, index, date)
    _pending_change_orders(builder)
    _operations(env, builder, parties)
    _field(env, builder, users)
    _portal(env, project, parties)
    _client_notes(env, builder, parties)
    return project


def _project(env, parties, users):
    prop = env["swd.property"].create({
        "x_partner_id": parties["holding"].id, "x_street": "19 Sandpiper Curve", "x_city": "Palm Shores",
        "x_zip": "33480", "x_state_id": florida_state(env).id, "x_property_type": "house",
    })
    return env["project.project"].create({
        "name": "19 Sandpiper Curve — Exterior envelope", "x_is_swd": True, "x_short_name": "Sandpiper envelope",
        "partner_id": parties["holding"].id, "x_property_id": prop.id, "x_project_type": "construction",
        "x_permit_authority": "Town of Palm Shores Building Division", "x_start_date": "2026-03-06",
        "x_target_date": "2027-01-15", "x_physical_status": "substantially_complete",
        "x_warranty_start": "2026-12-15", "x_warranty_product_years": 10, "x_warranty_labor_years": 2,
        "x_documentary_status": "pending_closeout", "user_id": users["site@swd.test"].id,
        "x_status_note": "Work substantially complete. Pivot entry door still in production at the manufacturer; "
                         "its delivery date is an estimate, not a guaranteed date.",
    })


def _pending_change_orders(builder):
    """A superseded revision, its current version awaiting signature, and a draft that never counts."""
    first = builder.change_order({
        "key": "co4", "contract": "main", "title": "Additional soffit lighting fixtures", "origin": "owner",
        "date": "2026-12-08", "state": "sent", "reason": "Owner requested 12 additional recessed fixtures.",
        "lines": [("Supply and install 12 recessed LED fixtures in soffit", 5400.00)],
        "milestones": [("100% upon completion", 100, "completion", "Upon completion", 0)],
    })
    revision = builder.env["swd.change.order"].browse(first.action_new_revision()["res_id"])
    revision.x_line_ids.write({"x_price_unit": 4850.00, "x_name": "Supply and install 12 recessed LED fixtures (revised fixture model)"})
    revision.action_send()
    builder.change_order({
        "key": "co5", "contract": "main", "title": "Driveway pavers (proposal)", "origin": "owner", "date": "2026-12-18",
        "state": "draft", "reason": "Draft proposal under preparation.", "lines": [("Driveway pavers allowance", 1500.00)],
    })


def _operations(env, builder, parties):
    project = builder.project
    openings = env["swd.opening"].create([_opening_vals(project, builder.contracts["main"], parties["maker"], row)
                                          for row in data.OPENINGS])
    project.action_swd_create_purchase_orders()
    order = project.x_purchase_ids[:1]
    order.write({"x_external_ref": "Q-4001", "x_promised_date": "2026-07-25"})
    order.button_confirm()
    received = openings.filtered(lambda o: o.x_code[0] != "E").mapped("x_purchase_line_id").ids
    for picking in order.picking_ids:
        receive_partial(picking, received)
    openings.filtered(lambda o: o.x_code[0] != "E").write({"x_state": "installed", "x_chk_installation": True,
                                                         "x_chk_waterproofing": True, "x_chk_removal": True})
    openings.filtered(lambda o: o.x_code[0] == "E").write({"x_state": "production", "x_expected_date": "2027-01-20"})
    _vendor_bill(env, order)
    _costs(env, builder, parties)


def _opening_vals(project, contract, maker, row):
    code, location, system, config, size, qty, approval, cost, _delivered = row
    return {
        "x_code": code, "x_project_id": project.id, "x_contract_id": contract.id, "x_location": location,
        "x_system": system, "x_configuration": config, "x_size_label": size, "x_quantity": qty,
        "x_approval_ref": approval, "x_unit_cost": cost, "x_unit_price": round(cost * 1.35, 2),
        "x_manufacturer_id": maker.id, "x_state": "approved", "x_frame_finish": "AAMA 2605 Black",
        "x_glass": '1/4" HS + 0.09 PVB + 1/4" HS', "x_opening_type": "slider" if "Slider" in system else "window",
    }


def _vendor_bill(env, order):
    """Bill only what was received: the PO keeps the rest as an open commitment."""
    action = order.action_create_invoice()
    bill = env["account.move"].browse(action.get("res_id")) if action.get("res_id") else order.invoice_ids[:1]
    if bill:
        bill.write({"invoice_date": "2026-08-05", "x_project_id": order.x_project_id.id})
        bill.action_post()


def _costs(env, builder, parties):
    project, main = builder.project, builder.contracts["main"]
    pergolas = builder.contracts["pergolas"]
    entries = [
        ("2026-04-02", "Structural steel — 4 columns and U-channel beam", "materials", 6400.00, [(main, 6400.00)]),
        ("2026-04-10", "Engineer first payment — wind-load calcs and sealed plans", "engineering", 1850.00, [(main, 1850.00)]),
        ("2026-08-14", "Sealant, anchors and shims", "materials", 200.00, [(main, 120.00), (pergolas, 80.00)]),
        ("2026-09-03", "Materials receipt — crew purchase", "materials", 142.00, [(main, 142.00)]),
        ("2026-08-25", "Stucco subcontractor — corrective work", "subcontractor", 12900.00, [(main, 12900.00)]),
    ]
    for date, name, category, amount, splits in entries:
        env["swd.cost.entry"].create({
            "x_date": date, "x_description": name, "x_category": category, "x_amount": amount,
            "x_partner_id": parties["store"].id,
            "x_allocation_ids": [Command.create({"x_project_id": project.id, "x_contract_id": c.id, "x_amount": a,
                                                 "x_basis": "Usage on site"}) for c, a in splits],
        })
    _labor(env, project, main)


def _labor(env, project, contract):
    installer = env["hr.employee"].create({"name": "Carlos Installer (demo)", "x_swd_day_rate": 350.0, "x_swd_crew_role": "installer"})
    helper = env["hr.employee"].create({"name": "Luis Helper (demo)", "x_swd_day_rate": 200.0, "x_swd_crew_role": "helper"})
    lines = [(installer, f"2026-12-{d:02d}", "day", 1.0) for d in (7, 8, 9, 10)]
    lines += [(helper, "2026-12-07", "day", 1.0), (helper, "2026-12-08", "day", 1.0), (helper, "2026-12-09", "half_day", 1.0)]
    for employee, date, unit, qty in lines:
        env["swd.labor.line"].create({"x_employee_id": employee.id, "x_project_id": project.id, "x_contract_id": contract.id,
                                      "x_date": date, "x_unit": unit, "x_quantity": qty, "x_task": "Window installation",
                                      "x_state": "approved"})
    env["swd.labor.line"].create({"x_employee_id": installer.id, "x_project_id": project.id, "x_date": "2026-12-11",
                                  "x_line_type": "bonus", "x_amount": 100.0, "x_state": "approved", "x_task": "Weekly bonus"})
    # The raise applies to future weeks only: existing lines keep 350.
    installer.x_swd_day_rate = 375.0


def _field(env, builder, users):
    project = builder.project
    permit = env["swd.permit"].create({"x_name": "Building permit", "x_kind": "building", "x_project_id": project.id,
                                       "x_authority": "Town of Palm Shores", "x_permit_number": "B-26-0417",
                                       "x_state": "submitted", "x_request_date": "2026-03-20"})
    permit.x_evidence_ids = [Command.link(builder.document("Building permit B-26-0417", "permit", "2026-04-24").id)]
    permit.action_approve()
    env["swd.permit"].create({"x_name": "Exterior paint color approval", "x_kind": "arc", "x_project_id": project.id,
                              "x_authority": "Architectural Review Commission", "x_state": "submitted",
                              "x_next_action": "Await commission meeting", "x_request_date": "2026-12-05"})
    final_ms = builder.milestone("main", 5)
    env["swd.permit"].create({"x_name": "Final building inspection", "x_kind": "inspection", "x_project_id": project.id,
                              "x_milestone_id": final_ms.id, "x_deadline": "2026-12-15", "x_approved_date": "2026-12-15", "x_state": "approved"})
    for location, item in (("Kitchen slider", "Adjust rollers"), ("Master bath", "Touch-up caulking")):
        env["swd.punch.item"].create({"x_project_id": project.id, "x_location": location, "x_description": item,
                                      "x_blocking_milestone_id": final_ms.id, "x_state": "accepted",
                                      "x_responsible_id": users["site@swd.test"].id})
    _progress(env, builder)
    _documents(builder)


def _progress(env, builder):
    project = builder.project
    for seq, (name, weight, progress, status, note) in enumerate(data.TRADES):
        env["swd.trade.progress"].create({"x_project_id": project.id, "x_sequence": seq, "x_name": name,
                                          "x_weight": weight, "x_progress": progress, "x_status": status, "x_note": note})
    for date, title, kind in data.UPDATES:
        update = env["swd.project.update"].create({"x_project_id": project.id, "x_date": date, "x_title": title, "x_kind": kind})
        if kind in ("delivery", "inspection"):
            update.x_photo_ids = [Command.link(builder.photo(title).id)]
        update.action_publish()


def _documents(builder):
    for title, kind, date in (("Final contract agreement (signed)", "contract", "2026-03-06"),
                              ("Supplier quote Q-4001 — 28 units (client copy)", "quote", "2026-04-10"),
                              ("Certificate of liability insurance", "insurance", "2026-03-01"),
                              ("Final inspection approval", "inspection", "2026-12-15"),
                              ("Window manufacturer warranty", "warranty", "2026-12-15")):
        builder.document(title, kind, date)
    builder.document("Supplier invoice with costs (INTERNAL)", "invoice", "2026-08-05", published=False)


def _portal(env, project, parties):
    grant_portal(project, parties["owner"], "robert.pierce@client.test", role="owner")
    grant_portal(project, parties["rep"], "james.whitmore@client.test", role="representative")


def _client_notes(env, builder, parties):
    """Una nota ya respondida en el contrato y otra pendiente sobre una puerta."""
    notes = env["swd.client.note"]
    answered = notes._swd_create_from_client(
        builder.contracts["fence"], "contract", parties["owner"], "Can the fence gate open towards the driveway instead of the garden?")
    answered.x_reply = "Yes. The gate will open towards the driveway, at no extra cost."
    answered.with_context(mail_notify_force_send=False).action_reply()
    door = builder.project.x_opening_ids.filtered(lambda o: o.x_code == "E01")
    notes._swd_create_from_client(
        door, "opening", parties["owner"], "Please call me the day before you deliver the entry door, so I can clear the hallway.")
