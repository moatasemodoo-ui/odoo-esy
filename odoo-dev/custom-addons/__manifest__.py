{
    'name': 'WhatsApp Business',
    'version': '19.0.10.0.0',
    'category': 'Discuss',
    'summary': 'Connect Odoo with the official WhatsApp Business Cloud API',
    'license': 'LGPL-3',
    'depends': ['base', 'mail', 'bus', 'sale_management', 'account', 'purchase', 'crm', 'project', 'stock'],
    'data': [
        'security/whatsapp_security.xml',
        'security/ir.model.access.csv',
        'views/whatsapp_views.xml',
        'views/res_config_settings_views.xml',
        'views/whatsapp_template_views.xml',
        'views/whatsapp_template_rule_views.xml',
        'views/whatsapp_business_views.xml',
        'wizard/whatsapp_new_conversation_views.xml',
        'views/whatsapp_menus.xml',
        'wizard/whatsapp_compose_wizard_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'whatsapp_connector/static/src/js/whatsapp_incoming_notification.js',
        ],
    },
    'application': True,
    'installable': True,
    'auto_install': False,
}
