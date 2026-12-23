"""Catálogo ficticio de sistemas: modelo, nombre, configuraciones, aprobación, costo y precio."""

CATALOG = [
    ("AIS-SF80", "Storefront fixed", "1 LITE", "FL-DEMO-1001", 1580.00, 2133.00),
    ("AIS-SGD20", "Sliding glass door", "XO / OX / XX", "FL-DEMO-1002", 6350.00, 8572.00),
    ("AIS-SW90", "Swing door", "Single leaf", "FL-DEMO-1003", 2980.00, 4023.00),
    ("AIS-SH34", "Single hung window", "OX", "FL-DEMO-1004", 1180.00, 1593.00),
    ("AIS-FX25", "Fixed window", "Fixed", "FL-DEMO-1005", 640.00, 864.00),
    ("AIS-PV50", "Pivot entry door", "XR", "FL-DEMO-1006", 26300.00, 35505.00),
    ("AIS-MUL", "Mullion", "Bay / reinforced", "FL-DEMO-1007", 168.00, 227.00),
]


def build(env, maker):
    return env["product.template"].create([{
        "default_code": code, "name": name, "x_swd_configurations": config, "x_swd_approval_ref": approval,
        "standard_price": cost, "list_price": price, "x_is_swd_system": True, "type": "consu",
        "x_swd_manufacturer_id": maker.id, "taxes_id": False, "supplier_taxes_id": False,
    } for code, name, config, approval, cost, price in CATALOG])
