/** @odoo-module **/

import { Component, useState, onWillStart, onMounted, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class MwcWhatsAppInbox extends Component {
    static template = "mohammed_whatsapp_community.WhatsAppInbox";

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({
            accounts: [],
            accountId: false,
            conversations: [],
            selected: false,
            messages: [],
            draft: "",
            search: "",
            loading: true,
            sending: false,
        });
        this.refreshTimer = null;
        this.refreshing = false;
        onWillStart(async () => {
            await this.loadAccounts();
            await this.loadConversations();
        });
        onMounted(() => {
            this.refreshTimer = window.setInterval(() => {
                if (!this.refreshing) {
                    this.refresh().catch((error) => console.warn("WhatsApp inbox refresh failed", error));
                }
            }, 5000);
        });
        onWillUnmount(() => {
            if (this.refreshTimer) window.clearInterval(this.refreshTimer);
        });
    }

    async loadAccounts() {
        this.state.accounts = await this.orm.searchRead(
            "mwc.whatsapp.account",
            [["state", "=", "connected"]],
            ["name", "display_phone_number", "company_id"],
            { limit: 100, order: "id desc" }
        );
        if (!this.state.accountId && this.state.accounts.length) {
            this.state.accountId = this.state.accounts[0].id;
        }
    }

    async loadConversations() {
        this.state.loading = true;
        try {
            const domain = this.state.accountId
                ? [["account_id", "=", this.state.accountId], ["active", "=", true]]
                : [["active", "=", true]];
            this.state.conversations = await this.orm.searchRead(
                "mwc.whatsapp.conversation",
                domain,
                ["name", "phone", "contact_name", "last_message", "last_message_date", "unread_count", "partner_id", "account_id"],
                { limit: 150, order: "last_message_date desc, id desc" }
            );
        } finally {
            this.state.loading = false;
        }
    }

    get filteredConversations() {
        const needle = (this.state.search || "").toLowerCase();
        if (!needle) return this.state.conversations;
        return this.state.conversations.filter((item) =>
            [item.name, item.phone, item.last_message].some((value) =>
                String(value || "").toLowerCase().includes(needle)
            )
        );
    }

    async onAccountChange(ev) {
        this.state.accountId = Number(ev.target.value) || false;
        this.state.selected = false;
        this.state.messages = [];
        await this.loadConversations();
    }

    async selectConversation(conversation) {
        this.state.selected = conversation;
        await this.loadMessages();
        await this.orm.call("mwc.whatsapp.conversation", "action_mark_read", [[conversation.id]]);
        conversation.unread_count = 0;
    }

    async loadMessages() {
        if (!this.state.selected) return;
        this.state.messages = await this.orm.searchRead(
            "mwc.whatsapp.message",
            [["conversation_id", "=", this.state.selected.id]],
            ["body", "direction", "message_type", "status", "message_date"],
            { limit: 200, order: "message_date asc, id asc" }
        );
    }

    async refresh() {
        if (this.refreshing) return;
        this.refreshing = true;
        try {
            const selectedId = this.state.selected && this.state.selected.id;
            await this.loadConversations();
            if (selectedId) {
                const current = this.state.conversations.find((item) => item.id === selectedId);
                if (current) {
                    this.state.selected = current;
                    await this.loadMessages();
                }
            }
        } finally {
            this.refreshing = false;
        }
    }

    async sendMessage() {
        const body = (this.state.draft || "").trim();
        if (!body || !this.state.selected || this.state.sending) return;
        this.state.sending = true;
        try {
            await this.orm.call(
                "mwc.whatsapp.conversation",
                "action_send_text",
                [[this.state.selected.id], body]
            );
            this.state.draft = "";
            await this.refresh();
            this.notification.add("Message sent to Meta for delivery.", { type: "success" });
        } catch (error) {
            this.notification.add(error.message || "Could not send the message.", { type: "danger" });
        } finally {
            this.state.sending = false;
        }
    }

    async onComposerKeydown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            await this.sendMessage();
        }
    }
}

registry.category("actions").add("mwc_whatsapp.inbox", MwcWhatsAppInbox);
