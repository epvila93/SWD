"""Pilot scenario "19 Sandpiper Curve" (fictitious names and figures): 15 agreements, $680,502.90 value, $593,102.90 paid.

Cifras inventadas: conservan la estructura de una obra real (anticipos, créditos, honorario, retención),
pero ningún monto, cotización ni costo corresponde a un cliente.
"""

SIX_STEP = [
    ("Initial deposit at signing", 30, "signing", "Mobilization, engineer and architect retainers, permit fees, steel, initial labor", 0),
    ("Permit issuance", 15, "permit", "Released against supplier POs, wire confirmations, permit receipt and engineer engagement", 0),
    ("Window and door delivery to site", 15, "delivery", "Triggers on actual delivery, not a calendar date", 0),
    ("Commencement of stucco and painting", 15, "progress", "Released when stucco and painting start", 0),
    ("Substantial completion", 15, "completion", "All trades installed and operational", 0),
    ("Final payment (retention)", 10, "punch_list",
     "Within 15 business days of punch list completion and final inspection approval", 15),
]
HALF_HALF = [
    ("Deposit (50%)", 50, "signing", "Released upon signature", 0),
    ("Final payment (50%)", 50, "installation_start", "Released upon installation", 0),
]
SINGLE = [("Single payment", 100, "completion", "Released upon completion", 0)]

CONTRACTS = [
    {"key": "main", "title": "Main contract — exterior envelope", "type": "main", "date": "2026-03-06",
     "duration": "90 business days from permit issuance", "milestones": SIX_STEP,
     "lines": [
         ("Windows and doors (excluding front entry door)", "Supplier quote Q-4001 · 28 units", 188400.00, "product"),
         ("Custom front entry pivot door", "Supplier quote Q-4002", 34250.00, "product"),
         ("Garage door", "Includes mechanical and keypad control", 21350.00, "product"),
         ("Balconies (north and south)", "Demolition, concrete, tile labor, railing labor", 68000.00, "modifications"),
         ("Stucco", "Portland-based, smooth finish", 49500.00, "finishes"),
         ("Painting", "Exterior, two coats", 24500.00, "finishes"),
     ]},
    {"key": "roofing", "title": "Roofing", "type": "additional", "date": "2025-11-28", "duration": "35 business days",
     "milestones": [("Deposit", 35, "signing", "Contract execution", 0),
                    ("Second payment", 50, "progress", "Tile installed", 0),
                    ("Final payment", 15, "inspection", "Final inspection approved by the Town of Palm Shores", 0)],
     "lines": [("Roofing system — tear-off, underlayment, flashing and installation", "", 46000.00, "installation")]},
    {"key": "railing", "title": "Glass railing", "type": "additional", "date": "2026-08-10", "milestones": HALF_HALF,
     "lines": [("Supply and installation of glass railing — 96 LF", "96 LF", 38400.00, "installation")]},
    {"key": "fence", "title": "Fence", "type": "additional", "date": "2026-08-15",
     "milestones": [("Deposit (50%)", 50, "signing", "Released upon signature", 0),
                    ("Progress (25%)", 25, "progress", "Posts and panels installed", 0),
                    ("Final payment (25%)", 25, "completion", "Fence completed and accepted", 0)],
     # Costo más honorario del 20%: el cliente ve cada línea y el honorario aparte.
     "fee": 20.0, "lines": [
         ("Fence feature wall panels", "", 9450.00, "product", 540, "sf"),
         ("Aluminum posts and caps", "", 14000.00, "product", 40, "ea"),
         ("Anchors, hardware and finish materials", "", 6550.00, "product"),
         ("Installation crew", "", 15000.00, "installation", 8, "day")]},
    {"key": "pergolas", "title": "Pergolas", "type": "additional", "date": "2026-07-01", "milestones": HALF_HALF,
     "lines": [("Pergolas — supply and installation", "", 21600.00, "installation")]},
    {"key": "ac_reloc", "title": "A/C relocation", "type": "additional", "date": "2026-06-15", "milestones": SINGLE,
     "lines": [("Relocation of A/C condensers", "", 9800.00, "modifications")]},
    {"key": "permit", "title": "Building permit fee", "type": "additional", "date": "2026-09-20", "milestones": SINGLE,
     "lines": [("Permit fee reimbursement — Town of Palm Shores", "As charged by the city", 8412.35, "permits")]},
    {"key": "tile", "title": "Tile and drainage", "type": "additional", "date": "2026-10-01", "milestones": SINGLE,
     "lines": [("Entry tile and drainage", "", 4200.00, "finishes")]},
    {"key": "ac_repair", "title": "A/C repair", "type": "additional", "date": "2026-10-05", "milestones": SINGLE,
     "lines": [("A/C repair", "", 6300.00, "other")]},
    {"key": "gutters", "title": "Gutters", "type": "additional", "date": "2026-10-10", "milestones": SINGLE,
     "fee": 15.0, "lines": [("Seamless gutters and downspouts", "", 5200.00, "installation"),
                            ("Helper — additional days, billed at cost", "", 300.00, "installation", 1, "ls", True)]},
    {"key": "arcom", "title": "ARCOM and expeditor", "type": "additional", "date": "2026-12-12", "milestones": SINGLE,
     "lines": [("ARCOM submittal and permit expediting", "", 6800.00, "permits")]},
    {"key": "cleaning", "title": "Site cleaning", "type": "additional", "date": "2026-12-12", "milestones": SINGLE,
     "lines": [("Final construction cleaning", "", 2400.00, "other")]},
]

CREDITS = [
    {"contract": "roofing", "milestone": 1, "amount": -4500.00, "reason": "Material credit — roofing tile", "date": "2026-06-18"},
    {"contract": "tile", "milestone": 0, "amount": -950.00, "reason": "Credit — materials supplied by owner", "date": "2026-10-01"},
]

CHANGE_ORDERS = [
    {"key": "co1", "contract": "main", "title": "Window/door integration, soffit, electrical, Cumaru ceiling",
     "origin": "owner", "date": "2026-06-02", "signed": "2026-06-04", "days": 21, "state": "approved",
     "reason": "Additional exterior improvement work requested by the Owner and not included in the original scope.",
     "lines": [("Exterior window and door integration — structural preparation, framing, casement 37x72, mull bar 2x8, weatherproofing", 12640.55),
               ("Structural and soffit construction — framing modifications, soffit construction, support framing", 23500.00),
               ("Electrical rough-in for soffit lighting — conduit, boxes, wiring pathways and labor", 12200.00),
               ("Cumaru tongue-and-groove wood ceiling — supply and installation", 24600.00)],
     "milestones": [("60% deposit upon approval", 60, "signing", "Upon approval", 0),
                    ("40% balance upon substantial completion", 40, "completion", "Upon substantial completion", 0)],
     "terms": "60% deposit upon approval · 40% balance upon substantial completion"},
    {"key": "co2", "contract": "main", "title": "Concealed damage — wall above garage", "origin": "concealed",
     "date": "2026-06-18", "signed": "2026-06-19", "days": 0, "state": "approved",
     "reason": "Deteriorated plywood sheathing discovered above the garage after demolition; roofing cannot proceed until repaired.",
     "lines": [("Remove stucco, replace deteriorated plywood, waterproofing and wall preparation for roofing", 4650.00)],
     "milestones": [("100% upon completion", 100, "completion", "Upon completion", 0)], "terms": "100% upon completion"},
    {"key": "co3", "contract": "main", "title": "Required corrective work — deteriorated stucco", "origin": "concealed",
     "date": "2026-07-21", "signed": "2026-08-02", "days": 0, "state": "approved",
     "reason": "Loose and deteriorated stucco discovered while removing shutters; new stucco cannot be applied over it.",
     "fee": 15.0,
     "lines": [("Material, wire lath, labor, demolition and chipping; replace damaged sheathing and framing", 15800.00)],
     "milestones": [("Released upon signature", 100, "signing", "Billed with the delivery milestone", 0)],
     "terms": "Released upon signature"},
]

# (target key, milestone index, amount)
PAYMENTS = [
    {"date": "2025-11-28", "method": "check", "memo": "Check #1031", "items": [("roofing", 0, 16100.00)]},
    {"date": "2026-03-06", "method": "wire", "memo": "BNK-88214", "items": [("main", 0, 115800.00)]},
    {"date": "2026-04-24", "method": "wire", "memo": "BNK-90551", "items": [("main", 1, 57900.00)]},
    {"date": "2026-06-05", "method": "wire", "memo": "BNK-92310", "items": [("co1", 0, 43764.33)]},
    {"date": "2026-06-20", "method": "check", "memo": "Check #1067", "items": [("roofing", 1, 18500.00)]},
    {"date": "2026-06-26", "method": "zelle", "memo": "ZL-4471", "items": [("co2", 0, 4650.00)]},
    {"date": "2026-07-03", "method": "wire", "memo": "BNK-93102", "items": [("pergolas", 0, 10800.00)]},
    {"date": "2026-07-15", "method": "wire", "memo": "BNK-93877", "items": [("ac_reloc", 0, 9800.00)]},
    {"date": "2026-07-30", "method": "wire", "memo": "BNK-94210", "items": [("main", 2, 57900.00)]},
    {"date": "2026-08-12", "method": "wire", "memo": "BNK-94733", "items": [("railing", 0, 19200.00)]},
    {"date": "2026-08-20", "method": "wire", "memo": "BNK-95020", "items": [("co3", 0, 18170.00), ("fence", 0, 27000.00)]},
    {"date": "2026-09-14", "method": "wire", "memo": "BNK-96115", "items": [("main", 3, 57900.00)]},
    {"date": "2026-09-30", "method": "wire", "memo": "BNK-96680", "items": [("pergolas", 1, 10800.00)]},
    {"date": "2026-10-15", "method": "wire", "memo": "BNK-97422",
     "items": [("main", 4, 57900.00), ("co1", 1, 29176.22), ("permit", 0, 8412.35)]},
    {"date": "2026-10-30", "method": "wire", "memo": "BNK-98010", "items": [("fence", 1, 13500.00)]},
    {"date": "2026-11-05", "method": "check", "memo": "Check #1102",
     "items": [("tile", 0, 3250.00), ("ac_repair", 0, 6300.00), ("gutters", 0, 6280.00)]},
]

# Conditions met but not yet billed: they make up the $73,900 reference invoice.
OPEN_CONDITIONS = [
    ("main", 5, "2026-12-15"), ("roofing", 2, "2026-12-10"), ("railing", 1, "2026-12-10"),
    ("arcom", 0, "2026-12-12"), ("cleaning", 0, "2026-12-12"),
]

# Openings from the client portal mockup (mark, location, system, config, size, qty, approval, unit cost, delivered)
OPENINGS = [
    ("001", "Front fix window", "AIS-SF80 Storefront", "1 LITE", '36" × 101"', 3, "FL-DEMO-1001", 1580.00, True),
    ("002", "Dining", "AIS-SGD20 Slider", "XO", '69" × 109¾"', 2, "FL-DEMO-1002", 6350.00, True),
    ("003", "Master", "AIS-SGD20 Slider", "OX", '120" × 109"', 1, "FL-DEMO-1002", 10700.00, True),
    ("004", "Bath", "AIS-SGD20 Slider", "OX", '69" × 96"', 1, "FL-DEMO-1002", 5480.00, True),
    ("005", "Balcony slider", "AIS-SGD20 Slider", "XO", '84" × 95"', 1, "FL-DEMO-1002", 6120.00, True),
    ("006", "Balcony slider", "AIS-SGD20 Slider", "OX", '84" × 95"', 1, "FL-DEMO-1002", 6120.00, True),
    ("007", "Bedroom 2", "AIS-SGD20 Slider", "OX", '120" × 97"', 1, "FL-DEMO-1002", 9350.00, True),
    ("008", "Bedroom 3", "AIS-SGD20 Slider", "XO", '120" × 97"', 1, "FL-DEMO-1002", 8900.00, True),
    ("009", "Balcony swing door", "AIS-SW90 Swing door", "Single leaf", '40" × 85"', 1, "FL-DEMO-1003", 2980.00, True),
    ("010", "Guest bed above kitchen", "AIS-SH34 LMI Single hung", "OX", '29" × 79"', 2, "FL-DEMO-1004", 1940.00, True),
    ("011", "Kitchen slider", "AIS-SGD20 Slider", "XXX (3) R", '124" × 109¾"', 1, "FL-DEMO-1002", 11450.00, True),
    ("012", "Living room slider", "AIS-SGD20 Slider", "XX", '91" × 109¾"', 3, "FL-DEMO-1002", 7880.00, True),
    ("013", "Fireplace window", "AIS-SF80 Storefront", "1 LITE", '32" × 96"', 4, "FL-DEMO-1001", 1390.00, True),
    ("014", "Glass block", "AIS-FX25 LMI Fixed", "Fixed", '20" × 84"', 3, "FL-DEMO-1005", 1310.00, True),
    ("015", "Glass block mullion", "Mullion", "22.5° bay", '108" × 2 5⁄16"', 2, "—", 150.00, True),
    ("016", "Bedroom 3 mullion", "Mullion", "1×3 reinforced", '80" × 1"', 1, "—", 90.00, True),
    ("E01", "Front entry pivot door", "AIS-PV50 Pivot", "Right opening (XR)", '72" × 106"', 1, "FL-DEMO-1006", 26300.00, False),
    ("E02", "Entry sidelites", "AIS-SF80 Storefront", "1 LITE", '40½" × 106"', 2, "FL-DEMO-1001", 1580.00, False),
]

TRADES = [
    ("Windows and doors", 30, 92, "in_progress", "All installed except the front entry. Pivot door in production, 12–14 week lead time."),
    ("Structural steel", 5, 100, "done", "4 columns and 30 ft U-channel beam installed."),
    ("Balconies (north / south)", 15, 100, "done", "Balconies completed."),
    ("Soffit and Cumaru ceiling", 15, 100, "done", "Completed."),
    ("Stucco", 15, 100, "done", "Corrective work and new stucco completed."),
    ("Painting", 10, 95, "in_progress", "Final touch-ups after punch list."),
    ("Roofing", 10, 100, "done", "Final inspection approved."),
]

UPDATES = [
    ("2026-03-06", "Main contract signed by both parties", "milestone"),
    ("2026-04-24", "Building permit issued by the Town of Palm Shores", "milestone"),
    ("2026-07-28", "Window and door units delivered to site, except the front entry", "delivery"),
    ("2026-08-02", "Change Order 003 signed — stucco work released", "change"),
    ("2026-10-15", "Payment received and applied to three agreements", "payment"),
    ("2026-12-10", "Roofing final inspection approved", "inspection"),
    ("2026-12-15", "Final inspection approved and punch list completed", "inspection"),
    ("2026-12-16", "Pivot entry door: manufacturer confirmed new ship date (not guaranteed)", "blocker"),
]
