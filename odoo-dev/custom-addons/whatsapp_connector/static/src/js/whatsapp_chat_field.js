/** @odoo-module **/

import { Component, onMounted, onPatched, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService, useBus } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

class WhatsAppChatField extends Component {
    static template = "whatsapp_connector.WhatsAppChatField";
    static props = { ...standardFieldProps };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({ messages: [], draft: "", loading: true, sending: false, windowOpen: false });
        this.conversationId = this.props.record.resId;
        this.messagesRef = useRef("messages");
        this.shouldScrollToBottom = false;
        onWillStart(async () => {
            await Promise.all([this.refreshMessages(), this.refreshWindowStatus()]);
        });
        onPatched(() => {
            if (this.shouldScrollToBottom && this.messagesRef.el) {
                this.messagesRef.el.scrollTop = this.messagesRef.el.scrollHeight;
                this.shouldScrollToBottom = false;
            }
        });
        onMounted(() => {
            this.env.bus.trigger("whatsapp_chat_popup_opened", { conversationId: this.conversationId });
            this.windowStatusTimer = setInterval(() => this.refreshWindowStatus(), 60 * 1000);
        });
        onWillUnmount(() => {
            clearInterval(this.windowStatusTimer);
            this.env.bus.trigger("whatsapp_chat_popup_closed", { conversationId: this.conversationId });
        });
        useBus(this.env.bus, "whatsapp_incoming_message", (event) => {
            if (Number(event.detail?.conversation_id) === this.conversationId) {
                this.refreshMessages();
                this.refreshWindowStatus();
            }
        });
    }

    async refreshWindowStatus() {
        if (!this.conversationId) {
            return;
        }
        const [conversation] = await this.orm.read(
            "whatsapp.conversation",
            [this.conversationId],
            ["customer_service_window_open"]
        );
        this.state.windowOpen = Boolean(conversation?.customer_service_window_open);
    }

    async refreshMessages() {
        if (!this.conversationId) {
            return;
        }
        this.state.loading = true;
        try {
            this.state.messages = await this.orm.searchRead(
                "whatsapp.message",
                [["conversation_id", "=", this.conversationId]],
                ["direction", "body", "message_date", "status"],
                { order: "message_date asc, id asc" }
            );
            this.shouldScrollToBottom = true;
        } finally {
            this.state.loading = false;
        }
    }

    async sendMessage() {
        const body = this.state.draft.trim();
        if (!body || this.state.sending) {
            return;
        }
        this.state.sending = true;
        try {
            await this.refreshWindowStatus();
            if (!this.state.windowOpen) {
                this.notification.add("The customer service window is closed. Open an approved template to contact this customer.", {
                    type: "warning",
                    sticky: true,
                });
                return;
            }
            await this.orm.call(
                "whatsapp.conversation",
                "action_send_chat_message",
                [[this.conversationId], body]
            );
            this.state.draft = "";
            await this.refreshMessages();
        } catch (error) {
            this.notification.add(error.data?.message || error.message || "Message could not be sent.", {
                type: "danger",
                sticky: true,
            });
        } finally {
            this.state.sending = false;
        }
    }

    onKeydown(event) {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            this.sendMessage();
        }
    }

    formatTime(value) {
        if (!value) {
            return "";
        }
        const date = new Date(`${value.replace(" ", "T")}Z`);
        return Number.isNaN(date.getTime())
            ? ""
            : new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" }).format(date);
    }
}

registry.category("fields").add("whatsapp_chat", {
    component: WhatsAppChatField,
    supportedTypes: ["one2many"],
});
