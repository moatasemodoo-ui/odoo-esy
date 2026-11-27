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
// the page reads the CURRENT user's settings from res.users (fields
// esy_launcher_*_size / esy_launcher_columns, edited in My Preferences
// — the Preferences page of the res.users form) through the @api.model
// method res.users.esy_get_launcher_settings (the same orm.call pattern
// core res.users.action_get uses, which the user menu calls to open My
// Preferences). The settings live on the user's own record, so changing
// one user's sizes never affects another user. Medium / Automatic is
// the default: if the call fails or returns nothing, the page keeps the
// base (Medium) rules and still works. The gear button in the top strip
// opens My Preferences, where the settings live; dark / light mode is
// NOT duplicated here — it stays in the account (user) menu.
const SIZE_DEFAULTS = {
    icon_size: "medium",
    tile_size: "medium",
    font_size: "medium",
    spacing: "medium",
    columns: "auto",
};
const SIZE_LETTER = { small: "s", medium: "m", large: "l" };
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
        this.state = useState({ settings: null });
        this.systrayRegistry = registry.category("systray");
        this._onSystrayUpdate = () => this.render();
        this.systrayRegistry.addEventListener("UPDATE", this._onSystrayUpdate);
        this.env.bus.addEventListener("MENUS:APP-CHANGED", this._onSystrayUpdate);
        onMounted(() => {
            // Hide the normal top bar while this fixed page is active.
            // Inner app pages never get this class, so they keep it.
            document.documentElement.classList.add("o_esy_apps_page");
            // The old overlay must never leave its "open" class behind.
            document.documentElement.classList.remove("o_tld_home_open");
            // Load the current user's Launcher sizes (Medium defaults
            // until they arrive — the base CSS rules ARE the Medium
            // values, so nothing flashes or shifts).
            this._loadSettings();
        });
        onWillUnmount(() => {
            document.documentElement.classList.remove("o_esy_apps_page");
            this.systrayRegistry.removeEventListener("UPDATE", this._onSystrayUpdate);
            this.env.bus.removeEventListener("MENUS:APP-CHANGED", this._onSystrayUpdate);
        });
    }

    get apps() {
        return this.menuService.getApps();
    }

    // CSS classes for the current user's sizes, applied to the page
    // root (see home_fullscreen.css). Unknown values fall back to
    // Medium / Automatic, so a stale or empty setting can never break
    // the layout. The "m" and "auto" classes are emitted too, so the
    // applied state is always explicit and provable in the DOM.
    get sizeClasses() {
        const s = { ...SIZE_DEFAULTS, ...(this.state.settings || {}) };
        const size = (v) => SIZE_LETTER[v] || "m";
        const cols = ["auto", "4", "5", "6", "7", "8"].includes(s.columns) ? s.columns : "auto";
        return [
            `o_esy_size_icon_${size(s.icon_size)}`,
            `o_esy_size_tile_${size(s.tile_size)}`,
            `o_esy_size_font_${size(s.font_size)}`,
            `o_esy_size_gap_${size(s.spacing)}`,
            `o_esy_cols_${cols}`,
        ].join(" ");
    }

    get settingsTitle() {
        return _t("Launcher settings");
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
