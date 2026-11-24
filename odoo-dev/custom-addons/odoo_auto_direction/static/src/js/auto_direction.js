/** @odoo-module **/

import { registry } from "@web/core/registry";
import { user } from "@web/core/user";

// Languages whose script runs right-to-left. Keep in sync with Odoo's
// own RTL language list; Arabic is the product's first language.
const RTL_LANG_RE = /^(ar|fa|ur|he|ps|sd)(_|-|$)/;

function applyDirection() {
    const lang = (user.lang || "").toLowerCase();
    const isRTL = RTL_LANG_RE.test(lang);
    const direction = isRTL ? "rtl" : "ltr";

    // Primary mechanism (fixed in Phase 7): the dir attribute.
    // direction.scss now keys off html[dir="rtl"] directly, so the
    // rules apply as soon as this attribute exists — no extra class
    // is needed for the stylesheet to work.
    document.documentElement.setAttribute("dir", direction);
    document.documentElement.style.direction = direction;

    const applyToBody = () => {
        document.body.setAttribute("dir", direction);
        document.body.style.direction = direction;
        // Compatibility mechanism (also fixed in Phase 7): the o_rtl
        // class that direction.scss used to depend on. Nothing in
        // this repo adds it — that was the dead mechanism — so this
        // service now adds/removes it, keeping any other CSS/JS that
        // still checks for body.o_rtl working.
        document.body.classList.toggle("o_rtl", isRTL);
        document.body.classList.toggle("o_ltr", !isRTL);
    };
    if (document.body) {
        applyToBody();
    } else {
        // The service normally starts after <body> exists; this is
        // only a guard so the class is never silently skipped.
        document.addEventListener("DOMContentLoaded", applyToBody, { once: true });
    }

    console.log("Odoo Auto Direction:", lang, direction);
}

registry.category("services").add("odoo_auto_direction", {
    start(env) {
        applyDirection();
        // Safety net (Round 7, live-verified symptom: Arabic text rendered
        // inside an LTR layout — navbar, form labels, tabs and chatter all
        // on LTR sides — even though user.lang is Arabic, so a single
        // application at service start is not enough: anything that
        // touches document.dir after this service starts (e.g. core
        // localization finishing) silently breaks RTL. Re-apply once the
        // web client is mounted; by then the session and core services
        // have settled. user.lang is read fresh on every call (it is a
        // getter over the synchronously embedded session info), so a
        // later re-application can only confirm the same direction.
        // Diagnose live in the browser console: this service logs
        // "Odoo Auto Direction: <lang> <direction>" on every run.
        env.bus.addEventListener("WEB_CLIENT_READY", applyDirection);
    },
});
