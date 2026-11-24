/** @odoo-module **/

import { cookie } from "@web/core/browser/cookie";
import { patch } from "@web/core/utils/patch";
import { PickingTypeDashboardGraphField } from "@stock/picking_type_dashboard_graph/picking_type_dashboard_graph_field";

/**
 * Odoo.Esy brand: dashboard bar colours (Round 7 part 15).
 *
 * Why a JS patch is unavoidable: the Inventory Overview bars are a
 * Chart.js CANVAS. CSS cannot recolour canvas bars (a filter would
 * only grey them further, and the bars are already grey). The colour
 * is chosen in JS by PickingTypeDashboardGraphField.getBarChartConfig()
 * in Odoo core (addons/stock/.../picking_type_dashboard_graph_field.js).
 *
 * What core does (verified against Odoo 19):
 *   past    -> getColor(8)  (red), present -> getColor(16) (orange),
 *   future  -> getColor(12) (teal), anything else -> the "sample"
 *   fallback getCustomColor(scheme, "#ebebeb", "#3C3E4B").
 * The trial database is in the sample state (no dated operations
 * yet), so every bar was the #ebebeb fallback — pixel-verified from
 * the user's screenshots: the bars are exactly #ebebeb in BOTH modes.
 * In dark mode the widget still used the LIGHT fallback, because it
 * reads Odoo's `color_scheme` cookie, which Minimalism's sun/moon
 * toggle does not set (Minimalism uses data-min-mode on
 * .o_web_client instead). So even real-data bars would have used
 * Odoo's default red/orange/teal palette, never the brand palette.
 *
 * What this patch does — and nothing else: it calls the original
 * getBarChartConfig() and then replaces ONLY the dataset's
 * backgroundColor array, one colour per point type, from the brand
 * palette. Everything else is core's: the click handler that opens
 * the operations for the clicked date category, the tooltips, the
 * scales, maintainAspectRatio:false. No core file is modified.
 *
 * Dark mode is read from Minimalism's data-min-mode attribute on
 * .o_web_client (the hook the user's toggle actually drives), with
 * Odoo's color_scheme cookie as a fallback for a client without
 * Minimalism. The sample/unknown colour is a visible muted neutral
 * in both modes — never white, never #ebebeb — so an empty database
 * still reads as a designed dashboard instead of a washed-out one.
 *
 * Brand palette (same tokens as odoo_esy_brand.css):
 *   past    deep emerald  / muted teal   (the least important bar)
 *   present emerald       / bright emerald (today — the focus)
 *   future  gold          / gold         (readable on both modes)
 *   sample  sage grey     / muted slate  (visible, clearly "no data")
 *
 * Dependency note: this file imports stock's widget, so
 * odoo_esy_brand declares "stock" in its depends. The product always
 * ships Inventory (core function 3) and flousflow_accounting already
 * depends on stock_account, so the import always resolves in an
 * Odoo.Esy installation. If stock were ever uninstalled the brand
 * module could not install either — by design, not by accident.
 */
const BRAND_BAR_COLORS = {
    light: {
        past: "#0a5f4f",
        present: "#0e7c66",
        future: "#e9a426",
        sample: "#9db3a8",
    },
    dark: {
        past: "#5b8a7d",
        present: "#2fbf8f",
        future: "#e9a426",
        sample: "#5b6b76",
    },
};

function isDarkMode() {
    const client = document.querySelector(".o_web_client");
    if (client && client.dataset.minMode) {
        return client.dataset.minMode === "dark";
    }
    return cookie.get("color_scheme") === "dark";
}

patch(PickingTypeDashboardGraphField.prototype, {
    getBarChartConfig() {
        const config = super.getBarChartConfig();
        const palette = isDarkMode() ? BRAND_BAR_COLORS.dark : BRAND_BAR_COLORS.light;
        const values = this.data[0].values;
        config.data.datasets[0].backgroundColor = values.map((pt) =>
            pt.type === "past"
                ? palette.past
                : pt.type === "present"
                ? palette.present
                : pt.type === "future"
                ? palette.future
                : palette.sample
        );
        return config;
    },
});
