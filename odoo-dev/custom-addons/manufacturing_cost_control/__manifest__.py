{
    "name": "Manufacturing Cost Control",
    "version": "19.0.1.0.0",
    "category": "Manufacturing/Manufacturing",
    "summary": "Manufacturing cost analysis, actual labor, material variance and valuation audit",
    "description": '''
Manufacturing Cost Control for Odoo 19 Community.
Adds non-posting analytical cost controls for multi-level manufacturing:
actual and standard work-center labor, material valuation analysis,
scrap and unbuild analysis, and manufacturing cost reports.
This module does not create accounting entries or alter stock valuation.
    ''',
    "author": "Custom",
    "license": "LGPL-3",
    "depends": ["mrp", "stock", "account"],
    "data": [
        "security/ir.model.access.csv",
        "views/manufacturing_cost_views.xml",
        "views/manufacturing_cost_menus.xml",
    ],
    "installable": True,
    "application": True,
}
