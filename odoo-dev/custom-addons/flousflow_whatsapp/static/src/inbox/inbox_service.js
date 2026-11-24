/** @odoo-module **/

import { registry } from "@web/core/registry";

export const whatsappInboxService = {
    dependencies: ["orm"],
    start(env, { orm }) {
        return {
            loadConversations() {
                return orm.searchRead(
                    "flousflow.whatsapp.conversation",
                    [["state", "not in", ["closed", "spam", "blocked"]]],
                    [
                        "name", "customer_display_name", "partner_id", "customer_phone_normalized", "assigned_user_id",
                        "state", "sla_state", "last_message_at", "number_id", "team_id", "lead_id",
                    ],
                    { limit: 100, order: "last_message_at desc, id desc" }
                );
            },
            loadMessages(conversationId) {
                return orm.searchRead(
                    "flousflow.whatsapp.message",
                    [["conversation_id", "=", conversationId]],
                    [
                        "direction", "source", "message_type", "body", "attachment_id",
                        "author_user_id", "state", "create_date", "attachment_name",
                        "attachment_mimetype", "attachment_size",
                    ],
                    { limit: 200, order: "create_date, id" }
                );
            },
            getLockInfo(conversationId) {
                return orm.call(
                    "flousflow.whatsapp.conversation", "get_write_lock_info", [[conversationId]]
                );
            },
            acquireLock(conversationId) {
                return orm.call(
                    "flousflow.whatsapp.conversation", "acquire_write_lock", [[conversationId]]
                );
            },
            claimConversation(conversationId) {
                return orm.call(
                    "flousflow.whatsapp.conversation",
                    "claim_and_acquire_write_lock",
                    [[conversationId]]
                );
            },
            heartbeat(conversationId) {
                return orm.call(
                    "flousflow.whatsapp.conversation", "heartbeat_write_lock", [[conversationId]]
                );
            },
            releaseLock(conversationId) {
                return orm.call(
                    "flousflow.whatsapp.conversation", "release_write_lock", [[conversationId], "close"]
                );
            },
            send(payload) {
                return orm.call("flousflow.whatsapp.message", "queue_outbound", [payload]);
            },
            openLead(conversationId) {
                return orm.call(
                    "flousflow.whatsapp.conversation", "action_open_lead_wizard", [[conversationId]]
                );
            },
            loadDocumentActions(conversationId) {
                return orm.call(
                    "flousflow.whatsapp.conversation", "get_document_actions", [[conversationId]]
                );
            },
            openDocumentWizard(conversationId, providerKey) {
                return orm.call(
                    "flousflow.whatsapp.conversation",
                    "action_open_document_wizard",
                    [[conversationId], providerKey]
                );
            },
        };
    },
};

registry.category("services").add("flousflowWhatsappInbox", whatsappInboxService);
