{
    "name": "Esy Full-Screen Apps Page (fixed home page, no top bar on the Applications list)",
    "version": "19.0.1.1.0",
    "category": "Hidden",
    "summary": "The Applications list is the fixed home page: it opens automatically on a fresh login, the grid button always returns to it, it shows full screen with no top bar and a clear top gap; inner pages keep the normal top bar.",
    "author": "Odoo.Esy",
    "license": "LGPL-3",
    "depends": ["web"],
    "assets": {
        "web.assets_backend": [
            "esy_home_fullscreen/static/src/css/home_fullscreen.css",
            "esy_home_fullscreen/static/src/xml/home_opener.xml",
            "esy_home_fullscreen/static/src/js/home_opener.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
