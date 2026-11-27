/** @odoo-module **/
// Esy Global Search — a comprehensive (شامل) search across the whole system.
//
// How it works (reuses Odoo 19's own command palette, no core change):
// - Odoo's web client already has a command palette (service "command",
//   opened by Ctrl+K). Out of the box it only searches registered commands
//   and, in the "/" namespace, apps + menu items. It has NO record search
//   (that is an Enterprise feature), so we add it here.
// - We register two providers in the "default" namespace, so typing ANY
//   letter shows ONE list with everything:
//     * "esy_menus"  — apps + menu items (ir.ui.menu, incl. submenus, with
//       their Arabic names), reusing computeAppsAndMenuItems + menuService
//       exactly like the built-in menu provider.
//     * "esy_records" — business records via orm.search_read (limit 5 per
//       model): customers (res.partner, by name/phone/email),
//       sales orders (sale.order, by ref/customer), products
//       (product.product, by name/code), invoices (account.move, by
//       number/customer/ref, invoice types only). Clicking a result opens
//       its form view.
// - A tiny invisible main component (EsyGlobalSearch) listens for a
//   printable key anywhere in the backend. When no real input is focused,
//   it opens the palette with the typed letter as the initial searchValue
//   (the palette input shows it and searches immediately). Enter opens the
//   selected result, arrows navigate, Escape closes — all built into the
//   palette. The search box stays hidden: there is no visible box until
//   the user types.
// - The Apps page hidden input (.o_tld_search) is explicitly NOT treated
//   as a real editable, so typing on the Apps page opens the palette
//   instead of filtering the app grid behind it. The old home_search.js
//   listeners were removed for the same reason (they would fight the
//   palette). The CSS that hides the Apps page search box is kept.

import { Component, useExternalListener } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { fuzzyLookup } from "@web/core/utils/search";
import { computeAppsAndMenuItems } from "@web/webclient/menus/menu_helpers";

const RESULT_LIMIT = 5;

// ---------------------------------------------------------------------------
// Suggestion groups (categories) in the palette, default namespace.
// ---------------------------------------------------------------------------
const commandCategoryRegistry = registry.category("command_categories");
commandCategoryRegistry.add("esy_apps", { name: _t("Apps") }, { sequence: 10 });
commandCategoryRegistry.add("esy_menu_items", { name: _t("Menu Items") }, { sequence: 20 });
commandCategoryRegistry.add("esy_partners", { name: _t("Customers") }, { sequence: 30 });
commandCategoryRegistry.add("esy_sale_orders", { name: _t("Sales Orders") }, { sequence: 40 });
commandCategoryRegistry.add("esy_products", { name: _t("Products") }, { sequence: 50 });
commandCategoryRegistry.add("esy_invoices", { name: _t("Invoices") }, { sequence: 60 });

// ---------------------------------------------------------------------------
// Record search: one spec per model. `label(row)` builds the suggestion
// text; it includes the identifier the user may have typed (name, phone,
// ref, partner) so the palette's fuzzy filter keeps the result.
// ---------------------------------------------------------------------------
const RECORD_SPECS = [
    {
        model: "res.partner",
        category: "esy_partners",
        fields: ["display_name", "phone", "email"],
        domain: (q) => [
            "|", "|",
            ["name", "ilike", q],
            ["phone", "ilike", q],
            ["email", "ilike", q],
        ],
        label: (r) => [r.display_name, r.phone].filter(Boolean).join(" · "),
    },
    {
        model: "sale.order",
        category: "esy_sale_orders",
        fields: ["name", "partner_id", "amount_total", "state"],
        domain: (q) => [
            "|", "|",
            ["name", "ilike", q],
            ["partner_id.name", "ilike", q],
            ["client_order_ref", "ilike", q],
        ],
        label: (r) => [r.name, r.partner_id && r.partner_id[1]].filter(Boolean).join(" — "),
    },
    {
        model: "product.product",
        category: "esy_products",
        fields: ["display_name", "default_code", "list_price"],
        domain: (q) => [
            "|",
            ["name", "ilike", q],
            ["default_code", "ilike", q],
        ],
        label: (r) => r.display_name,
    },
    {
        model: "account.move",
        category: "esy_invoices",
        fields: ["name", "partner_id", "amount_total", "move_type", "state"],
        // (name OR partner OR ref) AND move_type in invoice types.
        domain: (q) => [
            "|", "|",
            ["name", "ilike", q],
            ["partner_id.name", "ilike", q],
            ["ref", "ilike", q],
            ["move_type", "in", ["out_invoice", "out_refund", "in_invoice", "in_refund"]],
        ],
        label: (r) => [r.name, r.partner_id && r.partner_id[1]].filter(Boolean).join(" — "),
    },
];

const commandProviderRegistry = registry.category("command_provider");

// --- Menus + apps (عناصر القائمة), in the default namespace so they appear
// together with records when the user types a letter. ---
commandProviderRegistry.add("esy_menus", {
    provide(env, options = {}) {
        const menuService = env.services.menu;
        const q = (options.searchValue || "").trim();
        let { apps, menuItems } = computeAppsAndMenuItems(menuService.getMenuAsTree("root"));
        const result = [];
        if (q) {
            apps = fuzzyLookup(q, apps, (menu) => menu.label);
            fuzzyLookup(
                q,
                menuItems,
                (menu) => (menu.parents + " / " + menu.label).split("/").reverse().join("/")
            ).forEach((menu) => {
                result.push({
                    action() {
                        menuService.selectMenu(menu);
                    },
                    category: "esy_menu_items",
                    name: (menu.parents ? menu.parents + " / " : "") + menu.label,
                    href: menu.href,
                });
            });
        }
        apps.forEach((menu) => {
            result.push({
                action() {
                    menuService.selectMenu(menu);
                },
                category: "esy_apps",
                name: menu.label,
                href: menu.href,
            });
        });
        return result;
    },
});

// --- Business records, via the ORM. A missing/uninstalled model must never
// break the palette, so every model search is isolated in try/catch. ---
commandProviderRegistry.add("esy_records", {
    async provide(env, options = {}) {
        const q = (options.searchValue || "").trim();
        if (!q) {
            return [];
        }
        const orm = env.services.orm;
        const action = env.services.action;
        const jobs = RECORD_SPECS.map(async (spec) => {
            try {
                const rows = await orm.searchRead(spec.model, spec.domain(q), spec.fields, {
                    limit: RESULT_LIMIT,
                });
                return rows.map((row) => ({
                    name: spec.label(row),
                    category: spec.category,
                    action() {
                        action.doAction({
                            type: "ir.actions.act_window",
                            res_model: spec.model,
                            res_id: row.id,
                            views: [[false, "form"]],
                            target: "current",
                        });
                    },
                }));
            } catch (e) {
                return [];
            }
        });
        return (await Promise.all(jobs)).flat();
    },
});

// ---------------------------------------------------------------------------
// Invisible component: opens the palette when the user types a letter.
// ---------------------------------------------------------------------------
class EsyGlobalSearch extends Component {
    static template = "esy_home_search.EsyGlobalSearch";

    setup() {
        this.command = useService("command");
        this.paletteOpen = false;
        useExternalListener(document, "keydown", (ev) => this.onKeyDown(ev));
    }

    onKeyDown(ev) {
        // Palette already open (by us or via Ctrl+K) — let it handle keys.
        if (this.paletteOpen || document.querySelector(".o_command_palette")) {
            return;
        }
        if (ev.ctrlKey || ev.metaKey || ev.altKey) {
            return;
        }
        if (!ev.key || ev.key.length !== 1) {
            return;
        }
        // Do not hijack typing inside a real field. The Apps page hidden
        // search input (.o_tld_search) is the one exception: typing there
        // must open the palette instead of filtering the app grid.
        const target = ev.target;
        if (target && target.closest) {
            const editable = target.closest("input, textarea, select, [contenteditable]");
            const isHomeSearch = target.classList && target.classList.contains("o_tld_search");
            if (editable && !isHomeSearch) {
                return;
            }
        }
        const active = document.activeElement;
        if (active && active !== document.body && active.matches) {
            const isEditable = active.matches("input, textarea, select, [contenteditable]");
            const isHomeSearch = active.classList && active.classList.contains("o_tld_search");
            if (isEditable && !isHomeSearch) {
                return;
            }
        }
        // The keystroke must not also land in the focused element.
        ev.preventDefault();
        const homeInput = document.querySelector(".o_tld_search");
        if (homeInput) {
            homeInput.blur();
        }
        this.paletteOpen = true;
        try {
            this.command.openMainPalette({ searchValue: ev.key }, () => {
                this.paletteOpen = false;
                // Reset the Apps page grid filter, if a stray keystroke
                // reached the hidden input before the palette rendered.
                const input = document.querySelector(".o_tld_search");
                if (input && input.value) {
                    input.value = "";
                    input.dispatchEvent(new Event("input", { bubbles: true }));
                }
            });
        } catch (e) {
            this.paletteOpen = false;
        }
    }
}

registry.category("main_components").add("EsyGlobalSearch", { Component: EsyGlobalSearch });
