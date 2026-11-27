/** @odoo-module **/

// Esy Theme — dark/light protocol (rescue of the orphaned theme_light_dark).
//
// Behaviour source (verified 2026-11-28, not copied verbatim): the served
// backend JS bundle `web.assets_backend.min.js` hash 0e7ca78, file block
// `/theme_light_dark/static/src/js/theme_switch.js`, plus the audit
// (~/workspace/odoo-esy-work/fixes/theme-audit-20261127.md §3.1) and
// `esy_home_search/static/src/js/theme_menu.js` (the user-menu switch).
// The orphan's files exist nowhere on disk; this file re-implements the
// same observable behaviour in Odoo 19 `@odoo-module` form:
//
//   1. State: localStorage["odoo_theme_mode"], "light" or "dark",
//      default "light". SAME key as before, so saved preferences survive.
//   2. Application: the value is written as the `data-theme-mode`
//      attribute on <html>; the stylesheet in esy_theme.css is scoped
//      under `html[data-theme-mode="dark"]` / `...="light"`.
//   3. Safety net: a MutationObserver (debounced 200 ms) scans
//      `.o_action_manager` for hard-coded white elements and marks them
//      with `data-dk-surface` / `data-dk-surface2` / `data-dk-text` /
//      `data-dk-clear` so the dark stylesheet can recolour them; it also
//      marks purple navbar items with `data-nav-purple`.
//   4. The user-facing switch stays `esy_dark_mode` in the user menu
//      (theme_menu.js) — this module does NOT add a second switch, and
//      does NOT re-register the orphaned top-bar moon
//      (`theme_light_dark.switch`, hidden by home_search.css).
//
// Deliberately NOT rescued: the orphan's old overlay home (home_menu.js /
// HomeMenu component + `.o_tld_home` element). The real Applications page
// is `esy_home_fullscreen` (`/odoo/index`); it already hides
// `.o_tld_home` and removes the `o_tld_home_open` class.
//
// Mounting: besides running at bundle load (applyMode(getMode()) below),
// this module registers the invisible `EsyTheme` main component — the
// same pattern as `EsyGlobalSearch` in esy_home_search — so the protocol
// is (re)applied when the webclient mounts, and the module's presence is
// provable in the served bundle (`EsyTheme` / `esy_theme` markers).

import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";

const STORAGE_KEY = "odoo_theme_mode";

function getMode() {
    try {
        return localStorage.getItem(STORAGE_KEY) || "light";
    } catch {
        return "light";
    }
}

// Parse "rgb(r, g, b)" / "rgba(r, g, b, a)" into {r, g, b, a} (null if not
// a colour). Used to decide whether an element is "hard-coded white".
function parseColor(str) {
    const m = (str || "").match(/rgba?\(([^)]+)\)/);
    if (!m) {
        return null;
    }
    const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
}

// Blue channel of the nearest opaque ancestor background (0 if none).
// A light element on a dark parent needs no dark surface (it is cleared
// instead); a light element on a light parent gets a dark surface.
function parentBlue(el) {
    let p = el.parentElement;
    while (p) {
        const bg = parseColor(getComputedStyle(p).backgroundColor);
        if (bg && bg.a > 0.9) {
            return bg.b;
        }
        p = p.parentElement;
    }
    return 0;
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
    seen = new WeakSet();
}

// One pass over the action manager: mark hard-coded white elements.
// Runs only in dark mode; each element is visited once (WeakSet `seen`).
let seen = new WeakSet();
function fixElements() {
    if (document.documentElement.getAttribute("data-theme-mode") !== "dark") {
        return;
    }
    const root = document.querySelector(".o_action_manager");
    if (!root) {
        return;
    }
    const skip = new Set(["IMG", "CANVAS", "INPUT", "SELECT", "TEXTAREA", "SCRIPT", "STYLE"]);
    for (const el of root.querySelectorAll("*")) {
        if (seen.has(el)) {
            continue;
        }
        seen.add(el);
        if (el instanceof SVGElement || skip.has(el.tagName) || el.closest(".btn")) {
            continue;
        }
        const cs = getComputedStyle(el);
        if (cs.backgroundImage === "none") {
            const bg = parseColor(cs.backgroundColor);
            if (bg && bg.a > 0.9) {
                const min = Math.min(bg.r, bg.g, bg.b);
                if (min >= 220) {
                    const pb = parentBlue(el);
                    if (pb >= 45) {
                        el.setAttribute("data-dk-clear", "");
                    } else if (min >= 250 && pb <= 30) {
                        el.setAttribute("data-dk-surface", "");
                    } else {
                        el.setAttribute("data-dk-surface2", "");
                    }
                }
            }
        } else if (cs.backgroundImage.includes("gradient")) {
            const cols = cs.backgroundImage.match(/rgba?\([^)]+\)/g) || [];
            const allLight =
                cols.length > 0 &&
                cols.every((col) => {
                    const p = parseColor(col);
                    return p && p.a > 0.5 && Math.min(p.r, p.g, p.b) >= 220;
                });
            if (allLight) {
                el.setAttribute("data-dk-surface2", "");
            }
        }
        const c = parseColor(cs.color);
        if (c && Math.max(c.r, c.g, c.b) < 100) {
            el.setAttribute("data-dk-text", "");
        }
    }
}

// Navbar pass: mark purple-tinted items so the dark stylesheet can
// recolour them (`[data-nav-purple]` rules in esy_theme.css).
let seenNav = new WeakSet();
function fixNavbar() {
    const nav = document.querySelector(".o_main_navbar");
    if (!nav) {
        return;
    }
    for (const el of nav.querySelectorAll("*")) {
        if (seenNav.has(el) || el instanceof SVGElement) {
            continue;
        }
        seenNav.add(el);
        const bg = parseColor(getComputedStyle(el).backgroundColor);
        if (
            bg &&
            bg.a > 0.9 &&
            bg.b - bg.g >= 25 &&
            bg.r - bg.g >= 5 &&
            Math.max(bg.r, bg.g, bg.b) <= 200 &&
            Math.min(bg.r, bg.g, bg.b) >= 40
        ) {
            el.setAttribute("data-nav-purple", "");
        }
    }
}

function runFixes() {
    fixNavbar();
    fixElements();
}

let timer = null;
function schedule() {
    clearTimeout(timer);
    timer = setTimeout(runFixes, 200);
}

function applyMode(mode) {
    document.documentElement.setAttribute("data-theme-mode", mode);
    try {
        localStorage.setItem(STORAGE_KEY, mode);
    } catch {
        /* storage unavailable */
    }
    if (mode === "dark") {
        schedule();
    } else {
        clearFixes();
        schedule();
    }
}

// Apply the saved (or default) mode as soon as the bundle evaluates —
// same as the orphan did — so the first paint already has the right
// `data-theme-mode` attribute.
applyMode(getMode());

// Safety net: any DOM mutation re-schedules a fix pass (debounced).
// `theme_menu.js` also wakes this net after switching to dark by
// appending/removing a comment probe on <html>.
new MutationObserver(schedule).observe(document.documentElement, {
    childList: true,
    subtree: true,
});

// Invisible main component (same pattern as EsyGlobalSearch): guarantees
// the protocol is re-applied when the webclient mounts, and gives the
// module a provable marker in the served bundle.
class EsyTheme extends Component {
    static template = "esy_theme.EsyTheme";
    static props = {};
    setup() {
        applyMode(getMode());
    }
}

registry.category("main_components").add("EsyTheme", { Component: EsyTheme });

// Debug handle (read-only state + apply; mirrors the orphan's
// `window.__tldDebug` habit). No secrets, no DOM writes beyond applyMode.
window.__esyTheme = { getMode, applyMode };
