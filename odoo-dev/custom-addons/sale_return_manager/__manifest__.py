{
    "name": "Sales Returns Manager",
    "version": "19.0.1.0.0",
    "category": "Sales/Sales",
    "summary": "Process good, damaged, and exchange returns from sales orders",
    "license": "LGPL-3",
    "depends": ["sale_stock", "account"],
    "data": [
        "data/sequence.xml",
        "security/ir.model.access.csv",
        "views/sale_return_views.xml",
        "report/sale_return_report.xml",
    ],
    "application": True,
    "installable": True,
}
