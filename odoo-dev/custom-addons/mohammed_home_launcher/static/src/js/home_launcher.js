/** @odoo-module **/

import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class MohammedHomeLauncher extends Component {
    static template = "mohammed_home_launcher.MohammedHomeLauncher";

    setup() {
        this.openApp = (app) => this._openApp(app);
        this.menuService = useService("menu");

        this.state = useState({
            apps: [],
            search: "",
            loading: true,
        });

        onWillStart(() => {
            this.state.apps = this.menuService.getApps();
            this.state.loading = false;
        });
    }

    get filteredApps() {
        const search = this.state.search.trim().toLowerCase();

        if (!search) {
            return this.state.apps;
        }

        return this.state.apps.filter((app) =>
            (app.name || "").toLowerCase().includes(search)
        );
    }

    async _openApp(app) {
        const findActionMenu = (menu) => {
            if (!menu) {
                return null;
            }

            if (menu.actionID) {
                return menu;
            }

            for (const childId of menu.children || []) {
                const child = this.menuService.getMenu(childId);
                const result = findActionMenu(child);

                if (result) {
                    return result;
                }
            }

            return null;
        };

        const target = findActionMenu(app);

        if (target) {
            await this.menuService.selectMenu(target);
        } else {
            console.warn("No accessible action found for app:", app.name);
        }
    }
}

registry.category("actions").add(
    "mohammed_home_launcher",
    MohammedHomeLauncher
);

