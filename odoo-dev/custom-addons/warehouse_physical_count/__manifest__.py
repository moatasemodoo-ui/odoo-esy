{
    'name': 'Warehouse Physical Count',
    'version': '19.0.1.0.0',
    'category': 'Inventory/Inventory',
    'summary': 'Simple physical inventory count by warehouse',
    'author': 'Custom',
    'license': 'LGPL-3',
    'depends': ['stock'],
    'data': [
        'security/ir.model.access.csv',
        'views/warehouse_count_views.xml',
    ],
    'application': True,
    'installable': True,
}
