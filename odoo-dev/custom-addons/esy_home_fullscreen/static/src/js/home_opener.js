/** @odoo-module **/
// Esy Home Opener — the Applications list is the FIXED HOME PAGE.
//
// What it does:
// - On a FRESH LOGIN (the web client loads with no action in the URL,
//   i.e. the user just logged in and landed on `/web`), it opens the
//   Applications list automatically (full screen, no top bar), so the
//   Apps list is the landing page.
// - On a refresh / deep link to a specific app (the URL hash already
//   has an action, e.g. `#action=...&menu_id=...`), it does NOTHING,
//   so it never yanks the user out of an app they are working in.
// - The grid (Applications) button itself already opens / returns to
//   the Apps list (theme_light_dark HomeMenu toggle) — this file only
//   adds the automatic open on a fresh login.
//
// Why it is done this way (proven from Odoo 19 core source, no core
// change, no home action in the DB):
// - Odoo 19 WebClient (webclient.js `loadRouterState`): on load it
//   reads the action from the URL (`actionService.loadState()`); if
//   there is none it falls back to `_loadDefaultApp()`, which selects
//   the FIRST root menu app. It does NOT consult the user's home
//   action (`res.users.action_id`) on startup, so setting a home
//   action in the DB would have no effect on the login landing page.
// - There is also no `ir.actions` record that opens the HomeMenu:
//   the Apps list is a `main_components` overlay
//   (`theme_light_dark.HomeMenu`, `homeMenuState.open`), not an
//   action, so a home action cannot open it.
// - The grid button IS the "home" mechanism in Odoo 19 (its button
//   has title "Home Menu" and hotkey "h"); the NavBar brand is the
//   current app's name, not a logo that goes home.
// - So the reliable way to land on the Apps list is to open it the
//   same way the user does: by clicking the grid button.
//
// Why a grid-button click and not an import of `homeMenuState`:
// - `homeMenuState` lives in `@theme_light_dark/js/home_menu`, and
//   `theme_light_dark` is an ORPHANED module (installed in the DB,
//   files missing, code only in the served bundle). Importing it
//   would hard-depend our backend JS on that orphaned module: if
//   the bundle is ever regenerated without it, the import fails and
//   can break the whole backend. A click on the public grid button
//   uses only the DOM interface the user clicks; if the HomeMenu
//   code ever vanishes, the click is simply a no-op and nothing
//   breaks.
//
// Timing:
// - This invisible main component mounts as part of
//   MainComponentsContainer. The NavBar (which holds the grid
//   button) is rendered before it in the WebClient template, so the
//   button is normally already in the DOM when we mount. We still
//   poll for it (100ms, up to 5s) to be safe against any timing
//   variation, and we click at most once per page load.
// - We check the URL hash in `onMounted`, which fires BEFORE the
//   WebClient's own `onMounted` runs `loadRouterState()` (children
//   mount before parents), so the hash we read is still the
//   ORIGINAL one from the page load — exactly what distinguishes
//   a fresh login (empty hash) from a refresh on an app.
// - Guard: right before clicking we check that the menu is not
//   already open (`o_tld_home_open` class on <html>), so a fast
//   user click on the grid button first can never make our click
//   close the menu again.

import { Component, onMounted } from "@odoo/owl";
import { registry } from "@web/core/registry";

class EsyHomeOpener extends Component {
    static template = "esy_home_fullscreen.HomeOpener";

    setup() {
        onMounted(() => this._openHomeOnFreshLogin());
    }

    _isFreshLogin() {
        // Fresh login: the web client loaded on `/web` with no action
        // in the URL hash. A refresh / deep link on a specific app
        // carries `action=` (and usually `menu_id=`) in the hash.
        const hash = window.location.hash || "";
        return !hash.includes("action=") && !hash.includes("menu_id=");
    }

    _openHomeOnFreshLogin() {
        if (!this._isFreshLogin()) {
            return;
        }
        // The menu starts closed (homeMenuState.open === false), so
        // one click on the grid button opens it. Poll briefly for
        // the button in case the NavBar is not in the DOM yet.
        let done = false;
        let tries = 0;
        const timer = setInterval(() => {
            tries += 1;
            if (done || tries > 50) {
                clearInterval(timer);
                return;
            }
            // Desktop grid button first, small-screen menu toggle
            // as a fallback (both are intercepted by the HomeMenu
            // document listener and toggle the Apps list).
            const btn =
                document.querySelector(".o_navbar_apps_menu button") ||
                document.querySelector(".o_menu_toggle");
            if (!btn) {
                return;
            }
            // Never close a menu the user already opened themselves.
            if (document.documentElement.classList.contains("o_tld_home_open")) {
                done = true;
                clearInterval(timer);
                return;
            }
            done = true;
            clearInterval(timer);
            btn.click();
        }, 100);
    }
}

registry.category("main_components").add("EsyHomeOpener", { Component: EsyHomeOpener });
