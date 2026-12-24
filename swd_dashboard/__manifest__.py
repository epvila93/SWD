{
    "name": "SWD Office Console",
    "version": "19.0.2.10.20261224",
    "summary": "Office dashboard: contracted vs collected, alerts, pending signatures, ready-to-invoice and project health",
    "category": "Services/Construction",
    "author": "SF Window and Door Supply Corp.",
    "license": "LGPL-3",
    "depends": ["swd_operations"],
    "data": [
        "views/swd_dashboard_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "swd_dashboard/static/src/dashboard/*",
            "swd_dashboard/static/src/pane_bar/*",
        ],
        "web.assets_web_dark": [
            "swd_dashboard/static/src/dark/*.dark.scss",
        ],
        "web.assets_unit_tests": [
            "swd_dashboard/static/tests/**/*",
        ],
    },
    "installable": True,
}
