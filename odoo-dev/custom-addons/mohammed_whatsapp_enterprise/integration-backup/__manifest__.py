{
    "name": "Mohammed WhatsApp Enterprise",
    "version": "19.0.1.0.2",
    "category": "Productivity",
    "summary": "WhatsApp conversations and templates",
    "author": "Mohammed",
    "license": "LGPL-3",
    "depends": ["base", "contacts", "web"],
    "data": [
        "security/ir.model.access.csv",
        "views/whatsapp_template_views.xml"
    ],
    "assets": {
        "web.assets_backend": [
            "mohammed_whatsapp_enterprise/static/src/js/whatsapp_panel.js",
            "mohammed_whatsapp_enterprise/static/src/xml/whatsapp_panel.xml",
            "mohammed_whatsapp_enterprise/static/src/scss/whatsapp_panel.scss"
        ]
    },
    "application": True,
    "installable": True
}