{
    "name": "Esy Full-Screen Apps Page (no top bar on the Applications list)",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "summary": "When the Applications list opens, show it full screen with no top bar, as one page; inner pages keep the normal top bar.",
    "author": "Odoo.Esy",
    "license": "LGPL-3",
    "depends": ["web"],
    "assets": {
        "web.assets_backend": [
            "esy_home_fullscreen/static/src/css/home_fullscreen.css",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
