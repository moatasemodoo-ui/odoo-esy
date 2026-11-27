import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError

# A valid Launcher background colour: a hex colour only (#rgb, #rrggbb
# or #rrggbbaa — exactly what Odoo 19's `color` widget produces from its
# native <input type="color"> picker, and what a user can also type by
# hand). Anything else is rejected: the getter below drops it and the
# page falls back to the theme default, so a bad value can never break
# the page or be injected raw into a style.
_ESY_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def _esy_clean_color(value):
    """Return a valid hex colour (lower-cased) or False.

    Empty / missing values return False too: empty means "no choice",
    i.e. use the theme default. Used both by the constraint (which
    rejects a bad stored value) and by esy_get_launcher_settings()
    (which silently falls back to the default for a bad value, e.g.
    one written before this validation existed).
    """
    if not value or not isinstance(value, str):
        return False
    value = value.strip().lower()
    return value if _ESY_COLOR_RE.match(value) else False


def _esy_clean_size_pct(value):
    """Return a valid Launcher size percentage (50–150) or 100.

    100 is the Medium default — the current size. Used by
    esy_get_launcher_settings() so a missing, non-numeric or
    out-of-range stored value falls back to today's size instead of
    breaking the page.
    """
    try:
        pct = int(value)
    except (TypeError, ValueError):
        return 100
    return max(50, min(150, pct))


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
    # The background colours (esy_launcher_bg_light / _dark, below) are
    # read by the same method and applied as an inline background on
    # the page root only — the tiles keep their own card surface.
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

    # --- Applications page (Launcher, /odoo/index) background colours ---
    # FREE colour choice, per user, per mode — NOT a preset list. The
    # user asked for «مع التكم ب الثيم اي لون اختر» ("with the theme
    # control, any colour I choose"): each field uses Odoo 19's `color`
    # widget (addons/web static/src/views/fields/color/color_field.js —
    # supportedTypes ["char"], a native <input type="color"> picker that
    # lets the user pick ANY colour, plus typing any hex value). There
    # are deliberately NO preset colours: presets would limit the user
    # to a fixed list, which is exactly what he rejected.
    # Two fields, one per mode, because one colour rarely suits both:
    # a light lavender that looks good in light mode can be unreadable
    # in dark mode (and vice versa). The Launcher applies the field
    # matching the CURRENT mode (see apps_page.js), so the two modes
    # never confuse each other. Empty (the default) means "no choice":
    # the theme default applies — light #D9D6E7, dark #252A36
    # (--esy-bg-app-launcher in esy_theme) — so a user who never sets
    # a colour sees exactly the current background.
    esy_launcher_bg_light = fields.Char(
        string="Launcher Background (Light Mode)",
        help="Background colour of the Applications page in light mode. "
        "Pick any colour. Leave empty to use the theme default (#D9D6E7).",
    )
    esy_launcher_bg_dark = fields.Char(
        string="Launcher Background (Dark Mode)",
        help="Background colour of the Applications page in dark mode. "
        "Pick any colour. Leave empty to use the theme default (#252A36).",
    )

    # --- Applications page (Launcher, /odoo/index) background ON/OFF ---
    # The user asked «اريد التحكم في خلفية التطبيق المحيطه هل اريده
    # ام لا» ("I want to control the surrounding app background,
    # whether I want it or not"): one Boolean switch, per user, that
    # turns the surrounding page background on or off. Default ON
    # (True) — a user who never touches it sees exactly today's
    # background. When OFF, the Launcher root gets NO custom
    # background at all (apps_page.js adds the class
    # o_esy_launcher_bg_off and sets no inline background-colour):
    # the root is transparent, so the area behind the tiles shows the
    # plain underlying theme surface — the main backend background
    # (light #F7F7FA / dark #252A36, --esy-bg) — not the lavender,
    # not the chosen colour. The top strip keeps its own surface
    # (--esy-topbar-bg) and the tiles keep theirs, so the page stays
    # readable with the background off. When ON, the page background
    # is the user's chosen colour (esy_launcher_bg_light/_dark above)
    # or the theme default if none is chosen. The toggle takes effect
    # as soon as the user closes My Preferences (the Launcher
    # re-reads the settings on close, like the other settings) and
    # also on reload / mode switch, with no extra step.
    esy_launcher_bg_enabled = fields.Boolean(
        string="Show Launcher Background",
        default=True,
        help="Show the Applications page background (the area around "
        "the app tiles). Turn it off to hide the background colour "
        "and show the plain theme background instead.",
    )

    # --- Applications page (Launcher, /odoo/index) TILE background ---
    # The user named this element «بطاقة التطبيق» ("the app card"):
    # the white rounded square that holds the app icon, with the app
    # name below it. Its background is a SEPARATE free colour choice,
    # independent of the page background. Two fields, one per mode —
    # the same design as the page background, for the same reason: one
    # colour rarely suits both modes, and a per-mode field can never
    # leak a light-mode colour into dark mode (or vice versa). Each
    # uses Odoo 19's `color` widget (native picker, any colour, no
    # presets). Empty (the default) means "no choice": the theme card
    # colour applies — light #FFFFFF / dark #2A2F3B (--esy-card-bg).
    # The colour is applied ONLY to the app card (.o_esy_app) via the
    # CSS variable --esy-launcher-tile-bg on the page root (see
    # apps_page.js + home_fullscreen.css): the app ICONS (webIconData
    # images inside .o_esy_app_icon) are never touched — no
    # background, filter or colour is set on them — so they keep
    # their original colours. Card border, shadow, hover lift, press
    # and focus ring keep working unchanged with the new background.
    esy_launcher_tile_bg_light = fields.Char(
        string="App Card Background (Light Mode)",
        help="Background colour of the app card (بطاقة التطبيق — the "
        "small square behind each app icon) in light mode. Pick any "
        "colour. Leave empty to use the theme default (#FFFFFF).",
    )
    esy_launcher_tile_bg_dark = fields.Char(
        string="App Card Background (Dark Mode)",
        help="Background colour of the app card (بطاقة التطبيق — the "
        "small square behind each app icon) in dark mode. Pick any "
        "colour. Leave empty to use the theme default (#2A2F3B).",
    )

    # --- Applications page (Launcher, /odoo/index) CARD show/hide ---
    # The user asked «اريد اتحكم فيها هل اضهرها ام لا» ("I want to
    # control it, whether I show it or not") about the «بطاقة
    # التطبيق»: one Boolean switch, per user, that shows or hides
    # the CARD BACKGROUND — the white rounded square behind the app
    # icon. Default ON (True, shown) — the current look. When OFF,
    # the icon and its name appear BARE, directly on the page
    # background, with no white square behind them: apps_page.js
    # adds the class o_esy_launcher_tile_bg_off and the CSS makes
    # the card transparent (no background, no border, no shadow).
    # The app itself (icon + name + link) STAYS visible and
    # clickable in both cases — only the card's background square is
    # shown or hidden. The card colour (above) is independent: it
    # only applies while the card is shown. NOTE on interpretation:
    # this is a show/hide of the card BACKGROUND, not of whole apps
    # — hiding individual apps is a different, larger feature and
    # was NOT built; it needs the user's confirmation first.
    esy_launcher_tile_bg_enabled = fields.Boolean(
        string="Show App Card",
        default=True,
        help="Show the app card (بطاقة التطبيق — the white rounded "
        "square behind each app icon). Turn it off to show the icon "
        "and its name bare on the page background, with no square "
        "behind them. The app stays visible and clickable either way.",
    )

    # --- Applications page (Launcher, /odoo/index) CARD transparent ---
    # The user asked «مع خيار الشفاف او اختار الالوان» ("with the
    # transparent option, or choose the colours"): besides picking
    # any colour for the card background, the user can choose
    # TRANSPARENT (شفاف) — the card background becomes see-through,
    # so the icon and name appear directly on the page background
    # while the card STRUCTURE stays (border + shadow remain — that
    # is what makes it different from HIDDEN above, which removes
    # border and shadow too). ONE Boolean flag for both modes:
    # transparency has no colour, so it looks the same see-through
    # in light and dark mode and needs no per-mode split (the
    # per-mode colour pickers above stay for colours). It is a real
    # stored choice: True means transparent, False means "use the
    # colour (or the default)". An EMPTY colour field still means
    # the default card colour — never transparent — so transparent
    # can never happen by accident. Toggling it off restores the
    # previously chosen colour (the colour fields are kept, not
    # cleared). A Boolean has no bad value, so no validation is
    # needed beyond the flag itself; the colour fields keep their
    # hex-only validation.
    esy_launcher_tile_bg_transparent = fields.Boolean(
        string="Transparent App Card Background",
        default=False,
        help="Make the app card (بطاقة التطبيق) background transparent "
        "(شفاف): the icon and its name appear directly on the page "
        "background, while the card border and shadow stay. Turn it "
        "off to go back to the chosen colour (or the default).",
    )

    # --- Applications page (Launcher, /odoo/index) size, GRADUAL ---
    # ONE number drives the whole Launcher size: esy_launcher_size_pct,
    # a percentage from 50 to 150, 100 = the current Medium size (the
    # default — a user who never touches it sees exactly today's size).
    # The user asked for «والتحكم في الحجم من ب التدريج» ("control the
    # size gradually"): a SLIDER in My Preferences (widget "esy_slider",
    # a native <input type="range"> — Odoo 19 core has NO slider widget,
    # so this module defines its own tiny one, static/src/js/
    # slider_field.js, modelled on core's ColorField), so he can
    # fine-tune the size step by step instead of only Small/Medium/
    # Large. The Launcher reads the number through
    # esy_get_launcher_settings() and applies it as the CSS variable
    # --esy-launcher-scale on the page root (see apps_page.js):
    # icon, tile, label and gaps all scale from that ONE variable, so
    # they stay proportionate at every value — no overlap, no cut-off
    # names. The app-name font is clamped to at least 11px in CSS, so
    # even the smallest slider value stays readable.
    # The old four per-dimension Selection fields (icon/tile/font/
    # spacing, Phase 4) are KEPT in the model for compatibility and are
    # kept in sync by the onchanges below, but they are no longer shown
    # in the view and no longer drive the page: one gradual control
    # replaces four separate presets. The S/M/L preset below is a
    # convenience ONLY: picking it just moves the slider (Small 70,
    # Medium 100, Large 130); dragging the slider moves the preset to
    # the nearest value. Saved per user on res.users, like the other
    # appearance settings — NOT ir.config_parameter.
    esy_launcher_size_pct = fields.Integer(
        string="App Card Size",
        default=100,
        help="Size of the app cards (بطاقة التطبيق) on the Applications "
        "page, as a percentage. 100% is the current (Medium) size; 50 "
        "is the smallest, 150 the largest. Drag the slider to "
        "fine-tune it step by step. One number drives the whole card: "
        "its size, the gaps between cards and the app-name font size, "
        "so they stay proportionate.",
    )
    esy_launcher_size_preset = fields.Selection(
        [("small", "Small"), ("medium", "Medium"), ("large", "Large")],
        string="App Card Size Preset",
        default="medium",
        help="Shortcut for the App Card Size slider: Small sets it to "
        "70%, Medium to 100%, Large to 130%.",
    )

    @api.constrains("esy_launcher_size_pct")
    def _check_esy_launcher_size_pct(self):
        for user in self:
            pct = user.esy_launcher_size_pct
            if pct is not False and pct is not None and not 50 <= pct <= 150:
                raise ValidationError(
                    self.env._("App Size must be between 50% and 150%.")
                )

    @api.onchange("esy_launcher_size_preset")
    def _onchange_esy_launcher_size_preset(self):
        # A preset is only a shortcut: it moves the slider (and keeps
        # the old per-dimension fields in sync, for compatibility).
        preset = self.esy_launcher_size_preset
        if preset in ("small", "medium", "large"):
            self.esy_launcher_size_pct = {"small": 70, "medium": 100, "large": 130}[preset]
            self._esy_sync_legacy_size_fields(preset)

    @api.onchange("esy_launcher_size_pct")
    def _onchange_esy_launcher_size_pct(self):
        # Dragging the slider moves the preset to the nearest value
        # (and keeps the old per-dimension fields in sync).
        pct = self.esy_launcher_size_pct
        if pct is not False and pct is not None:
            preset = "small" if pct <= 85 else ("medium" if pct <= 115 else "large")
            self.esy_launcher_size_preset = preset
            self._esy_sync_legacy_size_fields(preset)

    def _esy_sync_legacy_size_fields(self, preset):
        """Keep the Phase 4 per-dimension size fields on the preset.

        They no longer drive the page (the slider does), but keeping
        them in sync means old data never contradicts the slider.
        """
        for fname in (
            "esy_launcher_icon_size",
            "esy_launcher_tile_size",
            "esy_launcher_font_size",
            "esy_launcher_spacing",
        ):
            setattr(self, fname, preset)

    @api.constrains(
        "esy_launcher_bg_light",
        "esy_launcher_bg_dark",
        "esy_launcher_tile_bg_light",
        "esy_launcher_tile_bg_dark",
    )
    def _check_esy_launcher_bg(self):
        for user in self:
            for fname in (
                "esy_launcher_bg_light",
                "esy_launcher_bg_dark",
                "esy_launcher_tile_bg_light",
                "esy_launcher_tile_bg_dark",
            ):
                value = getattr(user, fname)
                if value and not _esy_clean_color(value):
                    raise ValidationError(
                        self.env._(
                            "Launcher background must be a hex colour "
                            "(e.g. #D9D6E7), or left empty for the default."
                        )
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
            # Background colours: a valid hex colour, or None (= use the
            # theme default for that mode). An invalid stored value is
            # dropped here — never returned to the browser — so it can
            # never be injected into a style.
            "bg_light": _esy_clean_color(user.esy_launcher_bg_light) or None,
            "bg_dark": _esy_clean_color(user.esy_launcher_bg_dark) or None,
            # Surrounding-background toggle: True (default) shows the
            # page background; False hides it (plain theme surface).
            # A missing value (old record) means True — today's look.
            "bg_enabled": user.esy_launcher_bg_enabled
            if user.esy_launcher_bg_enabled is not None
            else True,
            # Tile background colours (per mode, same rule as the page
            # background): a valid hex colour, or None (= theme card
            # default: light #FFFFFF / dark #2A2F3B, --esy-card-bg).
            "tile_bg_light": _esy_clean_color(user.esy_launcher_tile_bg_light)
            or None,
            "tile_bg_dark": _esy_clean_color(user.esy_launcher_tile_bg_dark)
            or None,
            # App-card show/hide toggle: True (default) shows the card
            # background square; False hides it (bare icon + name on
            # the page background). A missing value means True.
            "tile_bg_enabled": user.esy_launcher_tile_bg_enabled
            if user.esy_launcher_tile_bg_enabled is not None
            else True,
            # App-card transparent flag: True means the card background
            # is see-through (border + shadow stay); False means use
            # the chosen colour (or the default). Default False.
            "tile_bg_transparent": bool(user.esy_launcher_tile_bg_transparent),
            # Gradual size: a percentage 50–150, 100 = Medium (the
            # current size). A missing/out-of-range value falls back to
            # 100, so the page never breaks on an empty or old record.
            "size_pct": _esy_clean_size_pct(user.esy_launcher_size_pct),
        }
        allowed_sizes = ("small", "medium", "large")
        for key in ("icon_size", "tile_size", "font_size", "spacing"):
            if values[key] not in allowed_sizes:
                values[key] = "medium"
        if values["columns"] not in ("auto", "4", "5", "6", "7", "8"):
            values["columns"] = "auto"
        return values
