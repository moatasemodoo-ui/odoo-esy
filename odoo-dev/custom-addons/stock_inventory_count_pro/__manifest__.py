# -*- coding: utf-8 -*-
{
    'name': 'جرد المخزون',
    'version': '19.0.1.0.1',
    'category': 'Inventory/Inventory',
    'summary': 'تطبيق مستقل لجرد المخزون يدويًا أو تلقائيًا',
    'author': 'Custom Development',
    'license': 'LGPL-3',
    'depends': ['stock'],
    'data': [
        'data/sequence.xml',
        'views/inventory_count_report_template.xml',
        'views/inventory_count_report_action.xml',
        'views/inventory_count_views.xml',
        'views/inventory_count_menus.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': True,
}
