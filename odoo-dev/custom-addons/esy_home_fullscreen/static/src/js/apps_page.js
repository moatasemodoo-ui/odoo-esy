/** @odoo-module **/

// Esy Fixed Applications Page — a REAL, STANDALONE page (a client action),
// NOT an overlay on top of another page.
//
// The user rejected the old HomeMenu overlay ("a page on top of a page":
// «لا تخليها صفحه فوق صفحه اريدها ثابته»). This page IS the Applications
// page: it is a real client action with the URL path "index", so it lives
// at /odoo/index as a fixed page. Clicking an app tile navigates to that
// app; the grid button (and /odoo/index) returns to this page.
//
// How the URL works (proven from Odoo 19 core, no core change):
// - The router parses /odoo/index as action "index" (router.js urlToState:
//   a plain path segment becomes action.tag/path).
// - The action service resolves it through this component's static
//   `path = "index"` (action_service.js _getActionParams looks the
//   actions registry up by `path`), exactly like Discuss resolves
//   /odoo/discuss through its static path "discuss".
// - So /odoo/index is a real page whose content IS the apps grid —
//   there is no underlying app page beneath it.
// - doAction("esy_home_apps") (by tag) renders the same page from the
//   grid button and from the fresh-login opener (home_controller.js).
//
// The top strip shows the five icons the user asked for — the company
// brand (logo + Odooplus name), the clock (attendance), the chat
// (Discuss), the activity (scheduled activities) and the account (user
// avatar + dropdown) — by rendering the REAL systray components from
// the systray registry (the same components the top bar renders, so
// they behave exactly like the top bar: the clock opens attendance,
// the chat opens Discuss with its unread count, the brand opens the
// company switcher, the activity opens the activities list with its
// count, and the account opens the user dropdown with the dark-mode
// switch, preferences and logout). Only those five are rendered; the
// rest of the top bar (app menus, theme switch) stays hidden on this
// page.
//
// ORDER — proven, not guessed: the array below is the NavBar's own
// order. Core NavBar (web/static/src/webclient/navbar/navbar.js)
// takes the systray registry entries (ordered by sequence, ascending)
// and reverses them, so the DOM order is DESCENDING sequence; in the
// user's Arabic RTL interface a flex row renders first-DOM rightmost,
// so the strip reads left-to-right in ASCENDING sequence — exactly
// like the normal top bar. Sequences proven from the LIVE served
// bundle /web/assets/2b11415/web.assets_backend.min.js on the test
// server (grep of the registration calls):
//   web.user_menu (account) ................. sequence 0
//   SwitchCompanyMenu (brand) ............... sequence 1
//   mail.activity_menu (activity) ........... sequence 20
//   mail.messaging_menu (chat) .............. sequence 25
//   hr_attendance.attendance_menu (clock) ... sequence 101
// So the strip reads left-to-right as [account, brand, activity,
// chat, clock] — the same as the normal top bar. NOTE: this corrects
// the earlier strip order [brand, clock, chat]: the attendance clock
// (sequence 101, the highest) sits at the right end of the strip and
// the chat before it, and the account avatar (sequence 0, the lowest)
// at the far left — matching the top bar. The order [brand, clock,
// chat, activity, account] was NOT used: it contradicts the proven
// registry order (the account would have to be rightmost, but its
// sequence 0 puts it leftmost, and the clock 101 puts it rightmost).
//
// The old overlay is killed, not reused (see home_fullscreen.css):
// - Its element (.o_tld_home) is forced display:none, so it can never
//   be seen again, whatever its state does.
// - Its "open" class (o_tld_home_open) is removed whenever this page
//   mounts and whenever an app tile is clicked: the orphaned theme's
//   own CSS makes the top bar transparent while that class is present,
//   so leaving it on would leave inner app pages with a transparent
//   top bar. The overlay's effect only re-adds the class when its
//   `open` state CHANGES, and opening an app does not change it, so
//   removing the class here sticks.

import { Component, onMounted, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { ErrorHandler } from "@web/core/utils/components";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";

// Per-user Launcher sizes (see home_fullscreen.css for the classes):
// the page reads the CURRENT user's settings from res.users — the
// GRADUAL size percentage (field esy_launcher_size_pct, 50–150,
// 100 = Medium) and Apps per Row (esy_launcher_columns), edited in My
// Preferences — through the @api.model method
// res.users.esy_get_launcher_settings (the same orm.call pattern core
// res.users.action_get uses, which the user menu calls to open My
// Preferences). The settings live on the user's own record, so changing
// one user's sizes never affects another user. Medium / Automatic is
// the default: if the call fails or returns nothing, the page keeps the
// base (Medium) rules and still works. The gear button in the top strip
// opens My Preferences, where the settings live; dark / light mode is
// NOT duplicated here — it stays in the account (user) menu.
//
// Per-user Launcher BACKGROUND (fields esy_launcher_bg_light /
// esy_launcher_bg_dark, same method, same Preferences group): a FREE
// colour choice per mode — the user picks ANY colour with Odoo 19's
// `color` widget (native colour picker), not a preset list. Empty
// (= null from the server) means "no choice": no inline style is set
// and the theme default applies (light #D9D6E7 / dark #252A36, the
// --esy-bg-app-launcher token). The colour is applied as an inline
// background on the page root ONLY — the tiles keep their own card
// surface and icons, and no other page is touched. The current mode is
// read from <html data-theme-mode> (set by esy_home_search theme_menu.js
// from localStorage["odoo_theme_mode"], default "light") and watched
// with a MutationObserver, so switching dark/light while ON the
// Launcher swaps to that mode's colour immediately, with no reload.
// The colour is validated here too (hex only): an invalid value is
// dropped and the default applies, so user input is never injected
// raw into a style.
const COLOR_RE = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/;
function _currentMode() {
    const mode =
        document.documentElement.getAttribute("data-theme-mode") ||
        (window.localStorage && window.localStorage.getItem("odoo_theme_mode")) ||
        "light";
    return mode === "dark" ? "dark" : "light";
}
const SIZE_DEFAULTS = {
    icon_size: "medium",
    tile_size: "medium",
    font_size: "medium",
    spacing: "medium",
    columns: "auto",
    bg_light: null,
    bg_dark: null,
    // Surrounding background toggle: true = show it (default).
    bg_enabled: true,
    // Tile background colours, one per mode (null = theme default).
    tile_bg_light: null,
    tile_bg_dark: null,
    // App-card show/hide toggle: true = show the card (default).
    tile_bg_enabled: true,
    // App-card transparent flag: true = see-through card background.
    tile_bg_transparent: false,
    // Gradual size: percentage 50–150, 100 = the current Medium size.
    size_pct: 100,
};
// Nearest S/M/L preset for a percentage (slider 50–150): the size
// classes below are emitted from the slider value, so the DOM still
// shows the Phase 4 classes and the CSS fallback scale matches.
const SIZE_PCT_LETTER = (pct) => (pct <= 85 ? "s" : pct <= 115 ? "m" : "l");
function _cleanSizePct(raw) {
    const pct = typeof raw === "number" ? Math.round(raw) : parseInt(raw, 10);
    if (Number.isNaN(pct)) {
        return 100;
    }
    return Math.max(50, Math.min(150, pct));
}
// (exactly like the NavBar: registry ascending, then reversed). In the
// user's Arabic RTL interface the strip therefore reads left-to-right
// as [account, brand, activity, chat, clock] — the same as the normal
// top bar (see the order note above).
const TOP_SYSTRAY_KEYS = [
    "hr_attendance.attendance_menu",
    "mail.messaging_menu",
    "mail.activity_menu",
    "SwitchCompanyMenu",
    "web.user_menu",
];

export class EsyAppsPage extends Component {
    static template = "esy_home_fullscreen.AppsPage";
    static components = { ErrorHandler };
    static props = ["*"];
    static path = "index";
    static displayName = _t("Applications");

    setup() {
        this.menuService = useService("menu");
        this.ormService = useService("orm");
        this.actionService = useService("action");
        this.state = useState({ settings: null, mode: _currentMode() });
        this.systrayRegistry = registry.category("systray");
        this._onSystrayUpdate = () => this.render();
        this.systrayRegistry.addEventListener("UPDATE", this._onSystrayUpdate);
        this.env.bus.addEventListener("MENUS:APP-CHANGED", this._onSystrayUpdate);
        // Watch the mode attribute: switching dark/light while on the
        // Launcher must swap to that mode's background colour at once.
        this._modeObserver = new MutationObserver(() => {
            const mode = _currentMode();
            if (mode !== this.state.mode) {
                this.state.mode = mode;
            }
        });
        onMounted(() => {
            // Hide the normal top bar while this fixed page is active.
            // Inner app pages never get this class, so they keep it.
            document.documentElement.classList.add("o_esy_apps_page");
            // The old overlay must never leave its "open" class behind.
            document.documentElement.classList.remove("o_tld_home_open");
            this._modeObserver.observe(document.documentElement, {
                attributes: true,
                attributeFilter: ["data-theme-mode"],
            });
            // Load the current user's Launcher sizes (Medium defaults
            // until they arrive — the base CSS rules ARE the Medium
            // values, so nothing flashes or shifts).
            this._loadSettings();
        });
        onWillUnmount(() => {
            this._modeObserver.disconnect();
            document.documentElement.classList.remove("o_esy_apps_page");
            this.systrayRegistry.removeEventListener("UPDATE", this._onSystrayUpdate);
            this.env.bus.removeEventListener("MENUS:APP-CHANGED", this._onSystrayUpdate);
        });
    }

    get apps() {
        return this.menuService.getApps();
    }

    // CSS classes for the current user's sizes, applied to the page
    // root (see home_fullscreen.css). The GRADUAL size (size_pct,
    // 50–150) now drives icon / tile / font / gap together: the exact
    // scale is set as the --esy-launcher-scale variable in rootStyle
    // below, and the S/M/L classes emitted here carry the NEAREST
    // preset letter, so the applied state stays explicit and provable
    // in the DOM and the CSS fallback scale matches the slider. The
    // inline variable wins over the class fallback (inline style beats
    // a class rule for the same custom property), so the exact slider
    // value always applies. Unknown values fall back to Medium (100).
    // Columns are still the separate per-row setting.
    get sizeClasses() {
        const s = { ...SIZE_DEFAULTS, ...(this.state.settings || {}) };
        const pct = _cleanSizePct(s.size_pct);
        const letter = SIZE_PCT_LETTER(pct);
        const cols = ["auto", "4", "5", "6", "7", "8"].includes(s.columns) ? s.columns : "auto";
        const classes = [
            `o_esy_size_icon_${letter}`,
            `o_esy_size_tile_${letter}`,
            `o_esy_size_font_${letter}`,
            `o_esy_size_gap_${letter}`,
            `o_esy_cols_${cols}`,
        ];
        // Surrounding-background toggle OFF: mark the root so the CSS
        // drops the Launcher background token (transparent root shows
        // the plain theme surface behind the tiles). Default (missing
        // setting) is ON, so the class is only added when the user
        // explicitly turned the background off.
        if (s.bg_enabled === false) {
            classes.push("o_esy_launcher_bg_off");
        }
        // App-card show/hide toggle OFF: mark the root so the CSS
        // hides the card background square (bare icon + name on the
        // page background). Default is shown; the class is only added
        // when the user explicitly hid the card.
        if (s.tile_bg_enabled === false) {
            classes.push("o_esy_launcher_tile_bg_off");
        }
        return classes.join(" ");
    }

    // Gradual size as a clean percentage (50–150, default 100).
    get sizePct() {
        const s = { ...SIZE_DEFAULTS, ...(this.state.settings || {}) };
        return _cleanSizePct(s.size_pct);
    }

    get settingsTitle() {
        return _t("Launcher settings");
    }

    // The background colour for the CURRENT mode (light or dark), from
    // the current user's settings — a valid hex colour, or null. The
    // value is validated again here even though the server already
    // validated it: a bad value falls back to the theme default instead
    // of ever reaching a style attribute. Returns null when the
    // surrounding background is turned OFF (bg_enabled false): off
    // means NO custom background, not a different colour.
    get backgroundColor() {
        const s = { ...SIZE_DEFAULTS, ...(this.state.settings || {}) };
        if (s.bg_enabled === false) {
            return null;
        }
        const raw = this.state.mode === "dark" ? s.bg_dark : s.bg_light;
        if (typeof raw !== "string") {
            return null;
        }
        const value = raw.trim();
        return COLOR_RE.test(value) ? value : null;
    }

    // The CARD background for the CURRENT mode — a valid hex colour,
    // "transparent", or null (= theme card default light #FFFFFF /
    // dark #2A2F3B, --esy-card-bg). Three states, in order:
    //   1. Card HIDDEN (tile_bg_enabled false) → null (no background
    //      at all: no fill, no border, no shadow — see the
    //      o_esy_launcher_tile_bg_off CSS rules).
    //   2. Card TRANSPARENT (tile_bg_transparent true) → the literal
    //      "transparent": the fill is see-through, so the icon and
    //      name appear directly on the page background, while the
    //      card border and shadow STAY (that is what makes it
    //      different from hidden). The stored colour is kept, so
    //      unticking Transparent restores it.
    //   3. Otherwise the per-mode colour, validated with the hex
    //      regex; a bad value falls back to the default card colour.
    // Independent of the surrounding page background and its toggle.
    get tileBackgroundColor() {
        const s = { ...SIZE_DEFAULTS, ...(this.state.settings || {}) };
        if (s.tile_bg_enabled === false) {
            return null;
        }
        if (s.tile_bg_transparent === true) {
            return "transparent";
        }
        const raw = this.state.mode === "dark" ? s.tile_bg_dark : s.tile_bg_light;
        if (typeof raw !== "string") {
            return null;
        }
        const value = raw.trim();
        return COLOR_RE.test(value) ? value : null;
    }

    // Inline style for the page root (see apps_page.xml): the gradual
    // size as --esy-launcher-scale (size_pct / 100, e.g. 0.7 / 1 / 1.3),
    // which the CSS uses to scale icon, tile, label and gaps together
    // from the one variable — plus a background-colour when the user
    // chose one for this mode AND the surrounding background is ON;
    // empty otherwise, so the CSS token default applies untouched
    // (or, when the toggle is OFF, the o_esy_launcher_bg_off class
    // makes the root transparent). The card background, when the user
    // chose one for this mode — a colour, or "transparent"
    // (see-through, border and shadow stay) — is set as the
    // --esy-launcher-tile-bg variable on the root: the CSS applies it
    // ONLY to the app cards (.o_esy_app) — the app icons inside them
    // are never styled, so they keep their original colours. Recomputed on every render,
    // so a change saved in My Preferences applies as soon as the
    // dialog closes (openPreferences re-reads the settings) and a
    // mode switch applies at once (the MutationObserver updates
    // state.mode).
    get rootStyle() {
        const parts = [`--esy-launcher-scale: ${(this.sizePct / 100).toFixed(2)};`];
        const color = this.backgroundColor;
        if (color) {
            parts.push(`background-color: ${color};`);
        }
        const tileColor = this.tileBackgroundColor;
        if (tileColor) {
            parts.push(`--esy-launcher-tile-bg: ${tileColor};`);
        }
        return parts.join(" ");
    }

    async _loadSettings() {
        try {
            const settings = await this.ormService.call(
                "res.users",
                "esy_get_launcher_settings"
            );
            if (settings && typeof settings === "object") {
                this.state.settings = settings;
            }
        } catch {
            // No settings (old record, no access, offline): keep the
            // Medium defaults. The page must never fail to render
            // because a preference could not be read.
            this.state.settings = null;
        }
    }

    // Gear button in the top strip: open My Preferences (the same
    // action the account menu opens — orm.call("res.users",
    // "action_get") + current user id, exactly like user_menu_items.js
    // preferencesItem). It opens as a dialog, so the Launcher stays
    // behind it; when the dialog closes, re-read the settings so a
    // change applies immediately without a reload.
    async openPreferences() {
        try {
            const actionDescription = await this.ormService.call("res.users", "action_get");
            actionDescription.res_id = user.userId;
            await this.actionService.doAction(actionDescription);
            await this._loadSettings();
        } catch {
            // Preferences could not be opened: stay on the Launcher.
            console.warn("EsyAppsPage: could not open My Preferences");
        }
    }

    get topItems() {
        return this.systrayRegistry
            .getEntries()
            .filter(([key]) => TOP_SYSTRAY_KEYS.includes(key))
            .sort(([a], [b]) => TOP_SYSTRAY_KEYS.indexOf(a) - TOP_SYSTRAY_KEYS.indexOf(b))
            .map(([key, value]) => ({ key, ...value }))
            .filter((item) => ("isDisplayed" in item ? item.isDisplayed(this.env) : true));
    }

    handleItemError(error, item) {
        // Same as the NavBar: hide the faulty top item and rethrow.
        item.isDisplayed = () => false;
        Promise.resolve().then(() => {
            throw error;
        });
    }

    openApp(app) {
        if (!app) {
            return;
        }
        // Never leave the old overlay's "open" class behind: the
        // orphaned theme makes the top bar transparent while it is
        // present, and opening an app does not change the overlay's
        // state, so removing it here sticks.
        document.documentElement.classList.remove("o_tld_home_open");
        this.menuService.selectMenu(app);
    }
}

registry.category("actions").add("esy_home_apps", EsyAppsPage);
