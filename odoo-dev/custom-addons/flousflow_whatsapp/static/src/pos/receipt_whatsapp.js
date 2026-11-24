/** @odoo-module **/
// ============================================================================
// FlousFlow WhatsApp — "Send Receipt via WhatsApp" button on the POS receipt
// screen (Odoo 19, point_of_sale).
//
// !!! LIVE TESTING REQUIRED — READ BEFORE DEPLOYING !!!
//
// This file was written by STATIC inspection only. The Odoo core source
// (the `point_of_sale` module) is NOT present in this working copy, so NONE
// of the following could be verified here:
//
//   1. The import path `@point_of_sale/app/screens/receipt_screen/
//      receipt_screen` and the exported `ReceiptScreen` class name.
//   2. That `ReceiptScreen` exposes `this.pos` (via `usePos()`) and that
//      `this.pos.get_order()` returns the current order with `server_id`
//      (backend pos.order id, set after the order is pushed) and
//      `pos_reference` / `name`, plus `get_partner()`.
//   3. That the `notification` and `orm` services are usable from a POS
//      screen component in the installed build.
//   4. The template anchor in `receipt_whatsapp.xml`: the ReceiptScreen
//      template must contain a `div` with class `buttons`. If the installed
//      Odoo 19 template names that container differently, the template
//      inheritance fails loudly at POS load and the xpath must be adjusted
//      to the real container (see the comment in receipt_whatsapp.xml).
//
// DO NOT ship this to a live till without: loading the POS in the real
// Odoo 19 build, confirming the button appears on the receipt screen after
// a paid order with a partner, and sending a receipt end-to-end (single
// number + single phone, then the multi-choice fallback). See
// `logs/round4-pos-screen.md` for the full checklist.
//
// WHY THE RECEIPT SCREEN (and not the payment screen):
// the backend `pos.order` record — and therefore its `server_id` — only
// exists after the order is validated and pushed, i.e. on the receipt
// screen. On the payment screen there is nothing to send yet.
//
// HOW THE SEND WORKS (no new send path was invented):
// the button calls `pos.order.action_send_receipt_whatsapp_pos` (see
// `models/pos_order.py`). That method reuses the backend handler from the
// previous round: it runs the same guards as
// `pos.order.action_send_receipt_whatsapp`, creates the existing
// `flousflow.whatsapp.pos.order.send.wizard` with the single available
// number / customer phone, and calls its `action_send`, which builds the
// invoice PDF (posted invoice) or the plain-text receipt and queues it via
// `flousflow.whatsapp.message.queue_outbound`. When several numbers or
// several customer phones exist, the touchscreen cannot choose between
// them, so the server answers `ok: False` and the cashier is asked to send
// from the POS order form in the backend, where the wizard offers the
// choice.
// ============================================================================

import { patch } from "@web/core/utils/patch";
import { useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ReceiptScreen } from "@point_of_sale/app/screens/receipt_screen/receipt_screen";

patch(ReceiptScreen.prototype, {
    setup() {
        super.setup();
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.whatsappState = useState({ sending: false });
    },

    /**
     * Show the button only when the current order has a partner: without
     * a partner there is no customer phone to send the receipt to (the
     * backend guards would reject the send anyway; hiding the button
     * keeps the till screen clean).
     */
    get canSendReceiptWhatsapp() {
        const order = this.pos.get_order();
        if (!order) {
            return false;
        }
        const partner =
            typeof order.get_partner === "function" ? order.get_partner() : order.partner;
        return Boolean(partner);
    },

    /** Same label as the backend POS-order form button (already translated). */
    get whatsappButtonLabel() {
        return _t("Send Receipt via WhatsApp");
    },

    /**
     * Send the current receipt via WhatsApp.
     *
     * `server_id` is the backend pos.order id when the order has already
     * been pushed; `pos_reference` is sent as a fallback so the server can
     * resolve the order when `server_id` is not set yet. The server
     * answers `{ok, phone, message}` on success or `{ok: false, error}`
     * when the cashier must use the backend form instead.
     */
    async sendReceiptWhatsapp() {
        if (this.whatsappState.sending) {
            return;
        }
        const order = this.pos.get_order();
        if (!order) {
            return;
        }
        this.whatsappState.sending = true;
        try {
            const result = await this.orm.call(
                "pos.order",
                "action_send_receipt_whatsapp_pos",
                [order.server_id || 0],
                { pos_reference: order.pos_reference || order.name || false }
            );
            if (result && result.ok) {
                this.notification.add(
                    result.message ||
                        _t("Receipt queued for delivery to %(phone)s.", {
                            phone: result.phone,
                        }),
                    { type: "success" }
                );
            } else {
                this.notification.add(
                    (result && result.error) ||
                        _t("Could not send the receipt by WhatsApp."),
                    { type: "danger" }
                );
            }
        } catch (error) {
            this.notification.add(
                (error && error.data && error.data.message) ||
                    (error && error.message) ||
                    _t("Could not send the receipt by WhatsApp."),
                { type: "danger" }
            );
        } finally {
            this.whatsappState.sending = false;
        }
    },
});
