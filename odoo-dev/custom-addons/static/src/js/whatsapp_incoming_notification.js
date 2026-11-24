/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";

export const whatsappIncomingNotificationService = {
    dependencies: ["action", "bus_service", "notification"],
    start(env, { action, bus_service, notification }) {
        bus_service.subscribe("whatsapp_incoming_message", (payload) => {
            let closeNotification;
            closeNotification = notification.add(`${payload.display_name || ""}: ${payload.body || ""}`, {
                title: _t("New WhatsApp message"),
                type: "info",
                sticky: true,
                buttons: [
                    {
                        name: _t("Open Conversation"),
                        primary: true,
                        onClick: () => {
                            closeNotification?.();
                            action.doAction(payload.action);
                        },
                    },
                ],
            });
            if (payload.auto_open) {
                action.doAction(payload.action);
            }
        });
        bus_service.start();
    },
};

registry.category("services").add("whatsapp_incoming_notifications", whatsappIncomingNotificationService);
