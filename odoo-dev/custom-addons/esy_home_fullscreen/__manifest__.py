{
    "name": "Esy Fixed Applications Page (real standalone page at /odoo/index)",
    "version": "19.0.1.10.0",
    "category": "Hidden",
    "summary": "The Applications list is a REAL, standalone fixed page at /odoo/index (not an overlay): it opens automatically on a fresh login, the grid button always returns to it, it shows the brand, clock, chat, activity and account icons in a WordPress-style top bar and the app tiles below with a clear top gap; the page scrolls when there are more apps than fit, and the tile labels are theme-aware (readable in dark and light mode); inner pages keep the normal top bar. Launcher redesign: real card tiles on the --esy-* tokens (light #D9D6E7 / dark #252A36 background), hover lift + Teal border and press effect, and per-user appearance settings in My Preferences: a gradual App Card Size slider (50-150%, 100% = Medium) with Small/Medium/Large presets that just move the slider, a per-user Launcher background colour (free colour picker, any colour, one per mode, empty = theme default) with an on/off toggle (off = plain theme background), and a separate per-user App Card (بطاقة التطبيق) background — any colour (free picker, one per mode, empty = theme default), or Transparent (شفاف, see-through with border and shadow kept), with its own show/hide toggle (hidden = bare icon + name on the page background, still clickable; the app icons themselves never change).",
    "author": "Odoo.Esy",
    "license": "LGPL-3",
    "depends": ["web", "esy_theme"],
    "data": [
        "views/res_users_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "esy_home_fullscreen/static/src/css/home_fullscreen.css",
            "esy_home_fullscreen/static/src/xml/apps_page.xml",
            "esy_home_fullscreen/static/src/xml/slider_field.xml",
            "esy_home_fullscreen/static/src/js/apps_page.js",
            "esy_home_fullscreen/static/src/js/slider_field.js",
            "esy_home_fullscreen/static/src/js/home_controller.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
