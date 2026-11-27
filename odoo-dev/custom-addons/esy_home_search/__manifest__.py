{
    "name": "Esy Home Search (type-to-search, no visible box)",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "summary": "Hide the Apps page search box; typing still filters apps instantly.",
    "author": "Odoo.Esy",
    "license": "LGPL-3",
    "depends": ["web"],
    "assets": {
        "web.assets_backend": [
            "esy_home_search/static/src/css/home_search.css",
            "esy_home_search/static/src/js/home_search.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
