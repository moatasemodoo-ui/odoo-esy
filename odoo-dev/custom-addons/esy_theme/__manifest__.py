{
    "name": "Esy Theme (dark/light mode + Design Tokens)",
    "version": "19.0.1.4.0",
    "category": "Hidden",
    "summary": "Owns the dark/light mode (rescued from the orphaned theme_light_dark into real files) and the central --esy-* Design Tokens (light + dark palettes). Phase 4: the core backend chrome (navbar, list/form/kanban/calendar/pivot/graph, activity + Discuss, modals, buttons) consumes the tokens in both modes. Launcher phase: dark Applications-page background token (--esy-bg-app-launcher #252a36) and lifted-card shadow token (--esy-shadow-hover).",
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
