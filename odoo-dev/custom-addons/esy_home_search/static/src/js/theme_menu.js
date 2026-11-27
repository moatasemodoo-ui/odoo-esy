/** @odoo-module **/
// Esy theme toggle — moves the dark/light switch from the top bar into
// the user dropdown menu (and hides the top-bar moon icon).
//
// Proven source of the top-bar moon (2026-11-27, from the served backend
// bundle web.assets_backend.js id 1369): it is theme_light_dark.ThemeSwitch,
// registered in the systray registry as "theme_light_dark.switch"
// (sequence 1). theme_light_dark is INSTALLED in the DB but its files are
// MISSING everywhere — the code lives only in the stale cached bundle.
// Odoo 19 core `web` has NO dark/light toggle (no moon icon anywhere in
// webclient; core `color_scheme` is only for chart colours).
//
// The toggle itself is tiny: the mode is localStorage["odoo_theme_mode"]
// ("light"/"dark"), applied as the documentElement attribute
// "data-theme-mode"; the dark stylesheet is scoped under
// html[data-theme-mode="dark"]. This file re-implements that same tiny
// protocol (same key, same attribute), so the user-menu switch drives the
// very same dark mode — no theme_light_dark restore, no core change.
// The stale bundle also runs a MutationObserver safety net that recolors
// hard-coded white elements (data-dk-*); we wake it with a DOM mutation
// after switching to dark, and we clear the data-dk-* marks when switching
// to light (they are inert in light mode anyway, since the CSS is scoped
// under [data-theme-mode="dark"]).
//
// WARNING (latent risk, not fixed here): if the backend bundle is ever
// regenerated, the theme_light_dark code (toggle + dark stylesheet +
// safety net) will VANISH from the bundle because its files do not exist,
// and dark mode will break entirely. The proper long-term fix is to
// restore theme_light_dark's files or re-implement its dark stylesheet
// in a module that exists — that needs the user's approval.

import { markup } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";

const STORAGE_KEY = "odoo_theme_mode";

function getMode() {
    try {
        return localStorage.getItem(STORAGE_KEY) || "light";
    } catch {
        return "light";
    }
}

function clearFixes() {
    document
        .querySelectorAll("[data-dk-surface],[data-dk-surface2],[data-dk-text]")
        .forEach((el) => {
            el.removeAttribute("data-dk-surface");
            el.removeAttribute("data-dk-surface2");
            el.removeAttribute("data-dk-clear");
            el.removeAttribute("data-dk-text");
        });
}

function applyMode(mode) {
    document.documentElement.setAttribute("data-theme-mode", mode);
    try {
        localStorage.setItem(STORAGE_KEY, mode);
    } catch {
        /* storage unavailable */
    }
    if (mode === "dark") {
        // Wake the stale theme_light_dark safety net (MutationObserver on
        // documentElement): a DOM mutation makes it re-mark hard-coded
        // white elements so the dark stylesheet can recolor them.
        const probe = document.createComment("esy-theme");
        document.documentElement.appendChild(probe);
        probe.remove();
    } else {
        clearFixes();
    }
}

function toggleMode() {
    applyMode(getMode() === "dark" ? "light" : "dark");
}

// User-menu switch (core `web` renders type "switch" with a checkbox;
// the checkbox stops propagation, so the callback fires exactly once
// whether the user clicks the row or the checkbox). The label is static
// ("Dark mode") and the checkbox shows the current state. Sequence 47
// puts it right after the Online status (45) and before Preferences (50).
function darkModeItem(env) {
    return {
        type: "switch",
        id: "esy_dark_mode",
        description: markup`<span><i class="fa fa-moon-o me-2"/>${_t("Dark mode")}</span>`,
        callback: toggleMode,
        isChecked: getMode() === "dark",
        sequence: 47,
    };
}

registry.category("user_menuitems").add("esy_dark_mode", darkModeItem);

// Hide the orphaned top-bar moon button. Best effort: remove it from the
// systray registry (only works if this file evaluates after the stale
// theme_light_dark registration); the CSS rule in home_search.css
// (.o_theme_switch { display: none !important; }) is the guarantee.
try {
    registry.category("systray").remove("theme_light_dark.switch");
} catch {
    /* already absent */
}
