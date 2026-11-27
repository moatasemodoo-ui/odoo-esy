/** @odoo-module **/

// Esy Home Controller — the fixed Applications page is a REAL page.
//
// What it does:
// - On a FRESH LOGIN it opens the real fixed Applications page (the
//   client action "esy_home_apps", URL /odoo/index) once the web client
//   has loaded. It does NOT click the grid button any more: the grid
//   button used to open the old HomeMenu OVERLAY (a page on top of a
//   page), which the user rejected («لا تخليها صفحه فوق صفحه»).
// - It intercepts clicks on the grid (Applications) button and on the
//   small-screen menu toggle and navigates to the real fixed
//   Applications page instead, so the grid button always returns to
//   the fixed page.
//
// Why the fresh-login open is delayed (proven from Odoo 19 core):
// - WebClient.onMounted runs loadRouterState(), which falls back to
//   _loadDefaultApp() (the first app) when the URL has no action.
//   This component mounts BEFORE the WebClient, so opening the action
//   immediately would race with (and lose to) the default-app load.
//   Instead we wait for WEB_CLIENT_READY (fired right after
//   loadRouterState starts) plus a short delay, then our later
//   doAction wins (the action service keeps only the last doAction)
//   and replaces the default app with the fixed Applications page.
//   Our action is a pure client-side registry lookup (no RPC), so it
//   usually wins before the default app has even rendered.
// - On a refresh / deep link to a specific app we do NOTHING, so we
//   never yank the user out of an app they are working in.
// - On a direct load of /odoo/index we also do nothing: the router
//   already resolves it to this page by its static path (see
//   apps_page.js), so there is nothing to open.
//
// Why intercepting the grid button is safe against the old overlay:
// - The old overlay's listener is a CAPTURE-phase document listener
//   that calls stopPropagation() — but stopPropagation() does NOT stop
//   other listeners on the SAME node (document), only
//   stopImmediatePropagation() would. Our capture listener on the same
//   node still runs, so we always get the click and navigate.
// - Even if the overlay toggles open, its element is forced
//   display:none by CSS (see home_fullscreen.css), so it can never be
//   seen, and we remove its "open" class from <html> as well.

import { Component, onMounted, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class EsyHomeController extends Component {
    static template = "esy_home_fullscreen.HomeController";

    setup() {
        this.actionService = useService("action");
        // Decided at mount time, before the WebClient rewrites the URL
        // to the default app: a fresh login lands on /web or /odoo
        // with no action in the URL.
        this._freshLogin = this._isFreshLogin();
        onMounted(() => {
            this.env.bus.addEventListener("WEB_CLIENT_READY", this._onWebClientReady);
            document.addEventListener("click", this._onDocumentClick, true);
        });
        onWillUnmount(() => {
            this.env.bus.removeEventListener("WEB_CLIENT_READY", this._onWebClientReady);
            document.removeEventListener("click", this._onDocumentClick, true);
        });
    }

    _isFreshLogin() {
        const path = window.location.pathname || "";
        const hash = window.location.hash || "";
        const isLanding = path === "/web" || path === "/odoo" || path === "/odoo/";
        return isLanding && !hash.includes("action=") && !hash.includes("menu_id=");
    }

    _onWebClientReady = () => {
        if (!this._freshLogin) {
            return;
        }
        // Let loadRouterState's default-app load start first; our later
        // doAction wins and replaces it with the fixed Applications page.
        setTimeout(() => {
            this.actionService.doAction("esy_home_apps");
        }, 500);
    };

    _onDocumentClick = (ev) => {
        const target = ev.target;
        if (!(target instanceof Element)) {
            return;
        }
        if (target.closest(".o_navbar_apps_menu, .o_menu_toggle")) {
            // Never open the old overlay page: go to the real fixed
            // Applications page instead.
            ev.preventDefault();
            ev.stopPropagation();
            // The old overlay's own capture listener may already have
            // toggled its state; make sure it can never show.
            document.documentElement.classList.remove("o_tld_home_open");
            this.actionService.doAction("esy_home_apps");
        }
    };
}

registry.category("main_components").add("EsyHomeController", { Component: EsyHomeController });
