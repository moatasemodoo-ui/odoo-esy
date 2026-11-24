{
    "name": "FlousFlow WhatsApp - Meta Cloud API",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "Meta WhatsApp Cloud API connector for FlousFlow WhatsApp",
    "description": "Connects the FlousFlow Odoo 19 Community inbox to Meta WhatsApp Cloud API. Keeps the original inbox, routing, CRM, Sales and Accounting features.",
    "author": "Mohammed (integration addon) / Flous Flow (base addon attribution retained)",
    "license": "LGPL-3",
    "depends": ["flousflow_whatsapp", "web"],
    "data": [
        "views/meta_settings_views.xml",
        "views/number_meta_views.xml",
        "data/meta_cron.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
