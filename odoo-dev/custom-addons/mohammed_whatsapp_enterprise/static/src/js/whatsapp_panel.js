/** @odoo-module **/

import {
    Component,
    useState,
    onMounted,
    onWillUnmount,
} from "@odoo/owl";

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class MohammedWhatsAppPanel extends Component {
    static template = "mohammed_whatsapp_enterprise.WhatsAppPanel";

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");

        this.state = useState({
            open: false,
            conversations: [],
            selected: null,
            messages: [],
            text: "",
            sending: false,
        });

        this.refreshing = false;
        this.refreshTimer = null;

        onMounted(() => {
            this.refreshTimer = setInterval(async () => {
                if (this.state.open && !this.refreshing) {
                    try {
                        await this.refresh();
                    } catch (error) {
                        console.error("WhatsApp refresh error:", error);
                    }
                }
            }, 5000);
        });

        onWillUnmount(() => {
            if (this.refreshTimer) {
                clearInterval(this.refreshTimer);
            }
        });
    }

    async refresh() {
        if (this.refreshing) {
            return;
        }

        this.refreshing = true;

        try {
            const selectedId = this.state.selected
                ? this.state.selected.id
                : null;

            this.state.conversations = await this.orm.searchRead(
                "mohammed.whatsapp.conversation",
                [["active", "=", true]],
                ["name", "partner_id", "phone"],
                { limit: 50, order: "write_date desc" }
            );

            if (selectedId) {
                const current = this.state.conversations.find(
                    (item) => item.id === selectedId
                );

                if (current) {
                    this.state.selected = current;
                    this.state.messages = await this.orm.searchRead(
                        "mohammed.whatsapp.message",
                        [["conversation_id", "=", current.id]],
                        ["body", "direction", "state"],
                        { limit: 100, order: "create_date asc" }
                    );
                } else {
                    this.state.selected = null;
                    this.state.messages = [];
                }
            }
        } finally {
            this.refreshing = false;
        }
    }

    async togglePanel() {
        this.state.open = !this.state.open;

        if (this.state.open) {
            await this.refresh();
        }
    }

    async selectConversation(conversation) {
        this.state.selected = conversation;

        this.state.messages = await this.orm.searchRead(
            "mohammed.whatsapp.message",
            [["conversation_id", "=", conversation.id]],
            ["body", "direction", "state"],
            { limit: 100, order: "create_date asc" }
        );
    }

    async sendMessage() {
        const body = this.state.text.trim();

        if (!body || !this.state.selected || this.state.sending) {
            return;
        }

        this.state.sending = true;

        try {
            await this.orm.call(
                "mohammed.whatsapp.conversation",
                "send_whatsapp_message",
                [[this.state.selected.id], body]
            );

            this.state.text = "";

            await this.selectConversation(this.state.selected);

            this.notification.add(
                "تم إرسال الرسالة عبر WhatsApp",
                { type: "success" }
            );
        } catch (error) {
            console.error("WhatsApp sending error:", error);

            this.notification.add(
                error.message || "تعذر إرسال رسالة WhatsApp",
                { type: "danger" }
            );
        } finally {
            this.state.sending = false;
        }
    }
}

registry.category("systray").add(
    "mohammed_whatsapp_enterprise.panel",
    { Component: MohammedWhatsAppPanel },
    { sequence: 5 }
);