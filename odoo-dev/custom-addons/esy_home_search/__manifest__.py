{
    "name": "Esy Global Search (type anywhere, search the whole system)",
    "version": "19.0.2.0.0",
    "category": "Hidden",
    "summary": "Hidden global search: type any letter anywhere to open a suggestion list (menu items, apps, customers, sales orders, products, invoices).",
    "author": "Odoo.Esy",
    "license": "LGPL-3",
    "depends": ["web"],
    "assets": {
        "web.assets_backend": [
            "esy_home_search/static/src/css/home_search.css",
            "esy_home_search/static/src/xml/global_search.xml",
            "esy_home_search/static/src/js/global_search.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
