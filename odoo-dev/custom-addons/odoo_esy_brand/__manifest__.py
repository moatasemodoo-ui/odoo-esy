{
    "name": "Odoo.Esy Brand",
    "summary": "Odoo.Esy product identity: emerald/navy palette and Arabic-first typography over Minimalism",
    "version": "19.0.1.0.0",
    "category": "Themes/Backend",
    "author": "Odoo.Esy",
    "website": "https://odoo.esy",
    "license": "LGPL-3",
    "icon": "odoo_esy_brand/static/description/icon.png",
    "description": """
Odoo.Esy Brand is the product identity layer for Odoo.Esy, an
Arabic-first business-management system for small and medium companies
(sales, accounting, inventory, WhatsApp and HR sharing the same data,
cloud or on the client's own server, multi-company, scalable by adding
apps without rebuilding the system).

It is a thin layer on top of Minimalism, which stays the technical
theme base and is NOT modified by this module:

- Emerald/navy/gold palette, replacing Minimalism's default blue
  accent (#2563eb) and its plum Enterprise preset.
- Arabic-first system font stack. No webfont is downloaded and no
  external CDN is used: "Segoe UI", Tahoma, "Noto Kufi Arabic",
  "Noto Naskh Arabic", with a generic sans-serif fallback.
- A navy/emerald app-grid treatment so the home screen reads as
  Odoo.Esy, not as default Odoo.

How the accent override works (read before changing it):
Minimalism applies its admin accent preset as INLINE styles on <body>
(see minimalism_theme/static/src/js/preferences.js, applyPreferences),
and inline styles beat ordinary stylesheet rules. This module therefore
declares its --min-accent variables with !important, which is the only
stylesheet mechanism that overrides a non-!important inline custom
property. Consequence, by design: while Odoo.Esy Brand is installed,
the accent preset chosen in Settings -> Minimalism has no visible
effect. That is intentional for Phase 6 (one product identity), and
the clean long-term alternative -- adding an "esy" preset to
Minimalism's ACCENT_PRESETS (preferences.js + theme_config.py +
res_config_settings_views.xml) -- is documented in README.md and
requires a deliberate change to the third-party theme, so it was NOT
done here.

Install order: install minimalism_theme first, then odoo_esy_brand.
Both must stay installed; removing Minimalism removes the theme this
layer styles. web_dark_mode must NOT be installed together with
Minimalism (see logs/phase6-7.md). "stock" is a declared dependency
because the dashboard bar-colour patch (static/src/js/
dashboard_graph.js, Round 7 part 15) imports stock's picking-type
graph widget; Inventory is a core Odoo.Esy function, so stock is
always present in an Odoo.Esy installation.
""",
    "depends": ["web", "minimalism_theme", "stock"],
    "data": [
        "views/web_layout.xml",
        "views/web_login.xml",
        "views/minimalism_settings.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "odoo_esy_brand/static/src/css/odoo_esy_brand.css",
            "odoo_esy_brand/static/src/css/odoo_esy_dashboards.css",
            "odoo_esy_brand/static/src/js/title.js",
            "odoo_esy_brand/static/src/js/dashboard_graph.js",
        ],
        "web.assets_frontend": [
            "odoo_esy_brand/static/src/css/odoo_esy_login.css",
        ],
        "point_of_sale.assets_pos": [
            "odoo_esy_brand/static/src/css/odoo_esy_pos.css",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
