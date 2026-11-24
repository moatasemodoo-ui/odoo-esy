
/** @odoo-module **/

import { registry } from "@web/core/registry";
import { user } from "@web/core/user";

function applyDirection() {
    const lang = (user.lang || "").toLowerCase();
    const isRTL = /^(ar|fa|ur|he|ps|sd)(_|-|$)/.test(lang);
    const direction = isRTL ? "rtl" : "ltr";

    document.documentElement.setAttribute("dir", direction);
    document.documentElement.style.direction = direction;

    if (document.body) {
        document.body.setAttribute("dir", direction);
        document.body.style.direction = direction;
    }

    console.log("Odoo Auto Direction:", lang, direction);
}

registry.category("services").add("odoo_auto_direction", {
    start() {
        applyDirection();
    },
});
