/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { WebClient } from "@web/webclient/webclient";

/**
 * Odoo.Esy brand: browser tab title.
 *
 * Odoo's web client builds the tab title from the `title` service, and
 * WebClient.setup() fixes the product part to "Odoo"
 * (this.title.setParts({ zopenerp: "Odoo" })). That string lives in
 * `web` core code: it is not a setting and not an ordinary translatable
 * term, so the only way to change it without editing Odoo core is to
 * patch the WebClient. After the original setup (which assigns
 * this.title via useService("title")), this patch replaces the product
 * part with "Odoo.Esy", so tabs read "<action> - Odoo.Esy".
 *
 * No Odoo core file is modified and no core template is touched.
 * The patch point (WebClient.prototype.setup /
 * this.title.setParts({ zopenerp: ... })) is the mechanism documented
 * for Odoo 16/17/18 and in the Odoo 19 patching guide (patch() with
 * super.setup()), but it was NOT verified against a running Odoo 19
 * here (no Odoo in this environment): on first boot, confirm the tab
 * reads "<action> - Odoo.Esy" and, if Odoo 19 moved the call, adjust
 * the patched method. The login page title is handled separately by
 * the web.layout template inheritance in views/web_layout.xml, which
 * changes the default title fallback from "Odoo" to "Odoo.Esy".
 */
patch(WebClient.prototype, "odoo_esy_brand.WebClient", {
    setup() {
        super.setup();
        this.title.setParts({ zopenerp: "Odoo.Esy" });
    },
});
