/** @odoo-module **/
// SPDX-License-Identifier: LGPL-3.0-or-later

// Dashboard curves (accounting bank/cash cards) — theme-aware repaint.
//
// The bank/cash cards on the Accounting dashboard render a Chart.js line
// (widget "dashboard_graph", field kanban_dashboard_graph) and the
// Sales/Purchase cards a bar chart, from the journal's REAL data — no fake
// data anywhere here. The widget itself is Odoo core
// (web/views/fields/journal_dashboard_graph); we do NOT touch core, we
// patch it at runtime the same way graph_renderer.js patches the graph view.
//
// WHY a patch is needed: the core widget reads the Odoo color_scheme
// COOKIE at module load to pick light/dark colours. Minimalism dark mode
// is self-contained (its own dark bundles) and never sets that cookie,
// so the cookie always says "light".
//
// ROOT CAUSE 1 (why v1 never ran — loading): v1 was registered in
// web.assets_backend_lazy. Core web/views/view.js loads that bundle ONLY
// when a view's js_class is missing from the view registry. The Accounting
// Dashboard is a KANBAN view, and kanban IS in the eager
// web.assets_backend (via the views/**/* glob), so the lazy bundle is
// never requested on the dashboard page and the patch module never
// executes. FIX: this file MUST live in web.assets_backend (eager, loaded
// on every backend page), next to the theme's other JS.
//
// ROOT CAUSE 2 (why v1's bar logic was insufficient): even if v1 had
// loaded, it only repainted the "current" bar and kept past/future bars
// in the Odoo LIGHT palette — past #DCD0D9 (pale lavender, near-white),
// future #A5D8D7 (pale teal), current #ebebeb (near-white) — all washed
// out on a dark card. FIX (v2): repaint ALL bars in the brand accent with
// a clear hierarchy (past 55% opacity, current solid, future 35%).
//
// ROOT CAUSE 3 (why v2 fixed the bars but NOT the x-axis labels): v2 read
// the colours from the live Minimalism CSS variables
// (--min-ink / --min-line / --min-link) via getComputedStyle(document.body).
// Those variables are gated on body[data-min-mode="dark"], and that
// attribute is resolved by Minimalism from its own saved mode plus a
// `colorScheme` const captured once at service start
// (link[href*="web.assets_web_dark"] ? "dark" : "light"). In Odoo 19
// Community the server hardcodes color_scheme() to "light", so that const
// is "light" and an "auto" mode resolves to light — while the page itself
// can still render dark (Odoo native dark / the theme's dark SCSS bundle).
// The result, proven by the user's screenshot: the chart was drawn with
// LIGHT variable values (emerald bars, dark #0f172a ticks, light grid)
// on a DARK card, so the Arabic date labels under the bars were dark and
// unreadable, and the axis line stayed the light colour. The bars looked
// "fixed" only because emerald is visible in both modes.
// FIX (v3): do NOT trust the CSS variables at chart time. Detect dark
// from MULTIPLE signals (Minimalism data-min-mode OR the Odoo
// color_scheme cookie OR the loaded Odoo dark bundle) and use the theme's
// exact palette values (copied from theme.css, light and dark) keyed by
// that detection. Also re-render when the mode flips after the chart was
// drawn: keep the MIN:APPEARANCE_CHANGED listener and add a
// MutationObserver on the body's data-min-mode / class, because Odoo
// native dark changes do not fire the Minimalism bus event.
//
// This patch repaints the curve/bars in the brand accent and re-renders
// whenever the appearance changes.

import { JournalDashboardGraphField } from "@web/views/fields/journal_dashboard_graph/journal_dashboard_graph_field";
import { patch } from "@web/core/utils/patch";
import { useBus } from "@web/core/utils/hooks";
import { hexToRGBA } from "@web/core/colors/colors";
import { cookie } from "@web/core/browser/cookie";
import { onWillUnmount } from "@odoo/owl";

// Exact palette values from minimalism_theme/static/src/css/theme.css
// (.o_web_client.o_min_theme and [data-min-mode="dark"]).
const LIGHT = {
    accent: "#0e7c66", // --min-link (light)
    ink: "#0f172a", // --min-ink (light)
    line: "#e2e8f0", // --min-line / --min-border (light)
    surface: "#ffffff", // --min-surface (light)
    border: "#e2e8f0", // --min-border (light)
};
const DARK = {
    accent: "#2dd4bf", // --min-link (dark)
    ink: "#f1f5f9", // --min-ink (dark)
    line: "#2e3a52", // --min-line / --min-border (dark)
    surface: "#1e2637", // --min-surface (dark)
    border: "#2e3a52", // --min-border (dark)
};

// Is the page VISIBLY dark right now? Check every signal that can make
// the dashboard dark, because Minimalism's data-min-mode alone can disagree
// with what the user actually sees (see ROOT CAUSE 3 above).
function isDarkMode() {
    // Minimalism's own mode (set by applyPreferences).
    if (document.body.dataset.minMode === "dark") {
        return true;
    }
    // Odoo's color_scheme cookie — the same signal the core widget reads.
    if (cookie.get("color_scheme") === "dark") {
        return true;
    }
    // Odoo's native dark stylesheet loaded in the page.
    if (document.querySelector('link[href*="assets_web_dark"]')) {
        return true;
    }
    return false;
}

function themeColors() {
    return isDarkMode() ? { ...DARK } : { ...LIGHT };
}

patch(JournalDashboardGraphField.prototype, {
    setup() {
        super.setup(...arguments);
        const rerender = () => {
            if (this.chart) {
                this.renderChart();
            }
        };
        useBus(this.env.bus, "MIN:APPEARANCE_CHANGED", rerender);
        // Odoo native dark changes do not fire MIN:APPEARANCE_CHANGED, and
        // the mode attribute can also be applied after this chart was first
        // drawn, so watch the body attributes and redraw when they change.
        this._minModeObserver = new MutationObserver(rerender);
        this._minModeObserver.observe(document.body, {
            attributes: true,
            attributeFilter: ["data-min-mode", "class"],
        });
        onWillUnmount(() => {
            if (this._minModeObserver) {
                this._minModeObserver.disconnect();
            }
        });
    },

    getLineChartConfig() {
        const config = super.getLineChartConfig(...arguments);
        if (!document.body.classList.contains("o_min_theme")) return config;
        const { accent, ink, line, surface, border } = themeColors();
        const isSample = this.data[0].is_sample_data;
        const ds = config.data.datasets[0];
        // The curve itself in the brand accent; the fill under it subtle.
        // Sample data stays faded (10% / 5%) exactly like core does.
        ds.borderColor = isSample ? hexToRGBA(accent, 0.1) : accent;
        ds.backgroundColor = isSample ? hexToRGBA(accent, 0.05) : hexToRGBA(accent, 0.2);
        // Note: core hides both axes on line charts (x/y display:false),
        // so there are no grid/tick objects to recolour here; the guards
        // below are harmless no-ops kept for safety.
        const x = config.options.scales.x;
        if (x.grid) x.grid.color = line;
        if (x.border) x.border.color = line;
        if (x.ticks) x.ticks.color = ink;
        // Tooltip readable in both modes (core default is a dark box,
        // which is low-contrast on a dark card).
        const tip = config.options.plugins.tooltip;
        if (tip) {
            tip.backgroundColor = surface;
            tip.titleColor = ink;
            tip.bodyColor = ink;
            tip.borderColor = border;
            tip.borderWidth = 1;
        }
        return config;
    },

    getBarChartConfig() {
        const config = super.getBarChartConfig(...arguments);
        if (!document.body.classList.contains("o_min_theme")) return config;
        const { accent, ink, line, surface, border } = themeColors();
        const ds = config.data.datasets[0];
        // Repaint EVERY bar in the brand accent. Core's light palette
        // (past #DCD0D9, future #A5D8D7, current #ebebeb) is washed-out
        // white on a dark card, so keeping it for past/future was the
        // second defect. Hierarchy by opacity: past solid-ish (done),
        // current full accent (now), future faded (not yet).
        const values = this.data[0].values || [];
        ds.backgroundColor = ds.backgroundColor.map((color, i) => {
            const pt = values[i];
            if (!pt) return color;
            if (pt.type === "past") return hexToRGBA(accent, 0.55);
            if (pt.type === "future") return hexToRGBA(accent, 0.35);
            return accent; // current
        });
        // X axis: the Arabic date labels under the bars (ticks) and the
        // axis line under the chart (border) plus the vertical grid lines.
        // These MUST come from the detected mode (themeColors), not from
        // the CSS variables — see ROOT CAUSE 3.
        const x = config.options.scales.x;
        if (x.grid) x.grid.color = line;
        if (x.border) x.border.color = line;
        if (x.ticks) x.ticks.color = ink;
        const tip = config.options.plugins.tooltip;
        if (tip) {
            tip.backgroundColor = surface;
            tip.titleColor = ink;
            tip.bodyColor = ink;
            tip.borderColor = border;
            tip.borderWidth = 1;
        }
        return config;
    },
});
