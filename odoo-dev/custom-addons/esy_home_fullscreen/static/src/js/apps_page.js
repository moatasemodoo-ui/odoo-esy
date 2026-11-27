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
// The top strip shows the three icons the user asked for — the company
// brand (logo + Odooplus name), the clock (attendance) and the chat
// (Discuss) — by rendering the REAL systray components from the systray
// registry (the same components the top bar renders, so they behave
// exactly like the top bar: the clock opens attendance, the chat opens
// Discuss with its unread count, the brand opens the company switcher).
// Only those three are rendered; the rest of the top bar (app menus,
// user menu, theme switch) stays hidden on this page.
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

import { Component, onMounted, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { ErrorHandler } from "@web/core/utils/components";
import { _t } from "@web/core/l10n/translation";

// The three top icons, in the order that renders (in the user's Arabic
// RTL interface) as brand, clock, chat from left to right, matching the
// top bar the user showed us.
const TOP_SYSTRAY_KEYS = ["mail.messaging_menu", "hr_attendance.attendance_menu", "SwitchCompanyMenu"];

export class EsyAppsPage extends Component {
    static template = "esy_home_fullscreen.AppsPage";
    static components = { ErrorHandler };
    static props = ["*"];
    static path = "index";
    static displayName = _t("Applications");

    setup() {
        this.menuService = useService("menu");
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
