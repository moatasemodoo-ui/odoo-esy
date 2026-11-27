from odoo import api, fields, models


class ResUsers(models.Model):
    _inherit = "res.users"

    # --- Applications page (Launcher, /odoo/index) size settings ---
    # One setting per user: each user stores their own values on their
    # own res.users record, so changing one user's sizes never affects
    # another user. There is NO ir.config_parameter for these (a config
    # parameter is global to the whole database). Medium / Automatic is
    # the default everywhere, so a user who never touches the settings
    # gets exactly the standard layout.
    #
    # The Launcher page reads them through esy_get_launcher_settings()
    # (an @api.model method, the same pattern as core res.users.action_get
    # which the user menu calls via orm.call to open My Preferences) and
    # applies them as CSS classes on the page root (see apps_page.js).
    # The settings are edited in My Preferences (and in the Users form):
    # views/res_users_views.xml adds them to the Preferences page group
    # "other_preferences" — the group Odoo 19 core marks "meant to be
    # used in overrides" in both res.users form views.
    esy_launcher_icon_size = fields.Selection(
        [("small", "Small"), ("medium", "Medium"), ("large", "Large")],
        string="App Icon Size",
        default="medium",
        help="Size of the app icons on the Applications page.",
    )
    esy_launcher_tile_size = fields.Selection(
        [("small", "Small"), ("medium", "Medium"), ("large", "Large")],
        string="App Tile Size",
        default="medium",
        help="Size of the app tiles (cards) on the Applications page. "
        "The icon inside stays proportionate to the tile.",
    )
    esy_launcher_font_size = fields.Selection(
        [("small", "Small"), ("medium", "Medium"), ("large", "Large")],
        string="App Name Size",
        default="medium",
        help="Size of the app names under the icons on the Applications page.",
    )
    esy_launcher_spacing = fields.Selection(
        [("small", "Compact"), ("medium", "Comfortable"), ("large", "Spacious")],
        string="App Spacing",
        default="medium",
        help="Horizontal and vertical gaps between the app tiles on the "
        "Applications page.",
    )
    esy_launcher_columns = fields.Selection(
        [
            ("auto", "Automatic"),
            ("4", "4"),
            ("5", "5"),
            ("6", "6"),
            ("7", "7"),
            ("8", "8"),
        ],
        string="Apps per Row",
        default="auto",
        help="How many apps show per row on the Applications page. "
        "Automatic distributes them by screen width.",
    )

    @api.model
    def esy_get_launcher_settings(self):
        """Return the current user's Applications-page size settings.

        Called from the Launcher page (apps_page.js) via
        orm.call("res.users", "esy_get_launcher_settings"). Values are
        read from env.user, so each user gets their own settings. Any
        missing/unknown value falls back to the Medium / Automatic
        default, so the page never breaks on an empty or old record.
        """
        user = self.env.user
        values = {
            "icon_size": user.esy_launcher_icon_size or "medium",
            "tile_size": user.esy_launcher_tile_size or "medium",
            "font_size": user.esy_launcher_font_size or "medium",
            "spacing": user.esy_launcher_spacing or "medium",
            "columns": user.esy_launcher_columns or "auto",
        }
        allowed_sizes = ("small", "medium", "large")
        for key in ("icon_size", "tile_size", "font_size", "spacing"):
            if values[key] not in allowed_sizes:
                values[key] = "medium"
        if values["columns"] not in ("auto", "4", "5", "6", "7", "8"):
            values["columns"] = "auto"
        return values
