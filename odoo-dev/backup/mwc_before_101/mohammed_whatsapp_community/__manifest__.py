{
    "name": "Mohammed WhatsApp Community",
    "summary": "WhatsApp Cloud API inbox for Odoo 19 Community",
    "version": "19.0.1.0.0",
    "category": "Productivity/Discuss",
    "author": "Mohammed",
    "license": "OPL-1",
    "website": "",
    "depends": ["base", "contacts", "web"],
    "data": [
        "security/ir.model.access.csv",
        "security/record_rules.xml",
        "views/config_views.xml",
        "views/account_views.xml",
        "views/template_views.xml",
        "views/templates.xml",
        "views/menu.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "mohammed_whatsapp_community/static/src/js/inbox.js",
            "mohammed_whatsapp_community/static/src/xml/inbox.xml",
            "mohammed_whatsapp_community/static/src/scss/inbox.scss",
        ],
    },
    "application": True,
    "installable": True,
    "auto_install": False,
}
