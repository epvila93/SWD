{
    "name": "SWD Client Portal",
    "version": "19.0.2.10.20261224",
    "summary": "Private client portal: projects, contracts, change orders with e-signature, payments, schedule, progress and documents",
    "category": "Services/Construction",
    "author": "SF Window and Door Supply Corp.",
    "license": "LGPL-3",
    "depends": ["swd_operations", "portal"],
    "data": [
        "security/ir.model.access.csv",
        "security/swd_portal_security.xml",
        "views/swd_gallery_work_views.xml",
        "views/swd_portal_layout.xml",
        "views/swd_portal_pages.xml",
        "views/swd_portal_finance.xml",
        "views/swd_portal_site.xml",
        "views/swd_portal_estimate.xml",
        "views/portal_home.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "swd_portal/static/src/scss/swd_portal.scss",
            "swd_portal/static/src/scss/swd_carbon.scss",
            "swd_portal/static/src/scss/swd_brand.scss",
            "swd_portal/static/src/js/swd_portal.js",
        ],
    },
    "installable": True,
}
