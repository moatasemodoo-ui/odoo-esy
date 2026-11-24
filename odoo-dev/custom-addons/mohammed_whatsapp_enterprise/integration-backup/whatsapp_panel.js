/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class MohammedWhatsAppPanel extends Component {
    static template = "mohammed_whatsapp_enterprise.WhatsAppPanel";

    setup() {
        this.orm = useService("orm");
        this.state = useState({
            open: false,
            conversations: [],
            selected: null,
            messages: [],
            text: "",
        });
    }

    async togglePanel() {
        this.state.open = !this.state.open;
        if (this.state.open) {
            this.state.conversations = await this.orm.searchRead(
                "mohammed.whatsapp.conversation",
                [["active", "=", true]],
                ["name", "partner_id", "phone"],
                { limit: 50, order: "write_date desc" }
            );
        }
    }

    async selectConversation(c) {
        this.state.selected = c;
        this.state.messages = await this.orm.searchRead(
            "mohammed.whatsapp.message",
            [["conversation_id", "=", c.id]],
            ["body", "direction", "state"],
            { limit: 100, order: "create_date asc" }
        );
    }

    async sendMessage() {
        const body = this.state.text.trim();
        if (!body || !this.state.selected) return;
        await this.orm.create("mohammed.whatsapp.message", [{
            conversation_id: this.state.selected.id,
            body,
            direction: "out",
            state: "draft",
        }]);
        this.state.text = "";
        await this.selectConversation(this.state.selected);
    }
}

registry.category("systray").add(
    "mohammed_whatsapp_enterprise.panel",
    { Component: MohammedWhatsAppPanel },
    { sequence: 5 }
);
