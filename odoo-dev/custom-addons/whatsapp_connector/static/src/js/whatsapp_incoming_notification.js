/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";

export const whatsappIncomingNotificationService = {
    dependencies: ["action", "bus_service", "notification"],
    start(env, { action, bus_service, notification }) {
        const openConversations = new Set();
        const openingConversations = new Set();
        env.bus.addEventListener("whatsapp_chat_popup_opened", (event) => {
            const conversationId = Number(event.detail?.conversationId);
            if (conversationId) {
                openConversations.add(conversationId);
                openingConversations.delete(conversationId);
            }
        });
        env.bus.addEventListener("whatsapp_chat_popup_closed", (event) => {
            openConversations.delete(Number(event.detail?.conversationId));
        });

        const openConversation = (payload) => {
            const conversationId = Number(payload.conversation_id);
            if (openConversations.has(conversationId) || openingConversations.has(conversationId)) {
                return;
            }
            openingConversations.add(conversationId);
            action.doAction(payload.action).catch((error) => {
                openingConversations.delete(conversationId);
                notification.add(error.message || _t("Could not open the conversation."), {
                    type: "danger",
                    sticky: true,
                });
            });
        };

        bus_service.subscribe("whatsapp_incoming_message", (payload) => {
            env.bus.trigger("whatsapp_incoming_message", payload);
            if (payload.auto_open) {
                openConversation(payload);
            } else {
                notification.add(`${payload.display_name || ""}: ${payload.body || ""}`, {
                    title: _t("New WhatsApp message"),
                    type: "info",
                    sticky: true,
                    buttons: [{
                        name: _t("Open Conversation"),
                        primary: true,
                        onClick: () => openConversation(payload),
                    }],
                });
            }
        });
        bus_service.start();
    },
};

registry.category("services").add("whatsapp_incoming_notifications", whatsappIncomingNotificationService);
