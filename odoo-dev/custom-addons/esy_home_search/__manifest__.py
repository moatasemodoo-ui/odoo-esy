{
    "name": "Esy Global Search (type anywhere, search the whole system)",
    "version": "19.0.2.1.0",
    "category": "Hidden",
    "summary": "Hidden global search: type any letter anywhere to open a suggestion list (menu items, apps, customers, sales orders, products, invoices). Dark/light switch moved from the top bar into the user menu.",
    "author": "Odoo.Esy",
    "license": "LGPL-3",
    "depends": ["web"],
    "assets": {
        "web.assets_backend": [
            "esy_home_search/static/src/css/home_search.css",
            "esy_home_search/static/src/xml/global_search.xml",
            "esy_home_search/static/src/js/global_search.js",
            "esy_home_search/static/src/js/theme_menu.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
