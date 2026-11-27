{
    "name": "Esy Theme (dark/light mode + Design Tokens)",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "summary": "Owns the dark/light mode (rescued from the orphaned theme_light_dark into real files) and the central --esy-* Design Tokens (light + dark palettes). No visual change by itself: the rescued stylesheet is behaviour-equivalent to the old one, and the tokens are defined, not yet consumed by other views.",
    "author": "Odoo.Esy",
    "license": "LGPL-3",
    "depends": ["web"],
    "assets": {
        "web.assets_backend": [
            "esy_theme/static/src/css/esy_theme.css",
            "esy_theme/static/src/xml/esy_theme.xml",
            "esy_theme/static/src/js/esy_theme.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
