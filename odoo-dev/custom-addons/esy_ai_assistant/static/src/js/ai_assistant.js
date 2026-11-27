/** @odoo-module **/
// ESY AI Assistant — floating popup chat widget.
//
// The widget lives on every backend page (mounted through the
// "main_components" registry): a branded floating button in the
// bottom-right corner. Clicking it opens a popup chat panel ON TOP of
// the current page — it never navigates away, never opens a new page
// and never replaces the current view. The panel can be minimized
// (header only) or closed (back to the floating button); closing it
// leaves the underlying page exactly as it was.
//
// Messages go to /esy_ai_assistant/chat/message (plain JSON, json2
// route). The CSRF token comes from the web client's global
// `odoo.csrf_token` (the json2 dispatcher does not enforce CSRF
// itself, so the controller validates the token). Answers are
// rendered as plain text (t-esc), so no HTML from the model is
// ever executed.

import { Component, onMounted, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";

const MESSAGE_URL = "/esy_ai_assistant/chat/message";
const STATUS_URL = "/esy_ai_assistant/chat/status";

function getCsrfToken() {
    try {
        if (typeof odoo !== "undefined" && odoo.csrf_token) {
            return odoo.csrf_token;
        }
    } catch (e) {
        // The web client always sets odoo.csrf_token; fall back to an
        // empty token and let the server report the session problem.
    }
    return "";
}

class EsyAiAssistant extends Component {
    static template = "esy_ai_assistant.EsyAiAssistant";
    static props = {};

    setup() {
        this.action = useService("action");
        this.ui = {
            title: _t("AI Assistant"),
            subtitle: _t("Ask about the system or your company data"),
            welcome: _t(
                "Hello! I am the Odoo.Esy smart assistant. Ask me how to use the system, or about your sales, stock, customers and invoices."
            ),
            placeholder: _t("Type your question here…"),
            send: _t("Send"),
            close: _t("Close"),
            minimize: _t("Minimize"),
            maximize: _t("Maximize"),
            settings: _t("Settings"),
            keyWarning: _t(
                "The Gemini API key is not set yet. Ask the administrator to set it in the AI Assistant Settings."
            ),
            error: _t("Something went wrong. Please try again."),
        };
        this.state = useState({
            open: false,
            minimized: false,
            busy: false,
            statusLoaded: false,
            hasKey: true,
            isAdmin: false,
            settingsActionId: null,
            messages: [],
        });
        this.inputRef = useRef("input");
        this.messagesRef = useRef("messages");
        onMounted(() => {
            this.loadStatus();
        });
    }

    // -- status ------------------------------------------------------
    async loadStatus() {
        try {
            const data = await this.postJson(STATUS_URL, {});
            if (data && !data.error) {
                this.state.hasKey = !!data.has_api_key;
                this.state.isAdmin = !!data.is_admin;
                this.state.settingsActionId = data.settings_action_id || null;
            }
        } catch (e) {
            // If the status check fails, keep hasKey true; sending a
            // message will surface the real error instead.
        }
        this.state.statusLoaded = true;
    }

    postJson(url, payload) {
        return fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ...payload, csrf_token: getCsrfToken() }),
        }).then((resp) => resp.json());
    }

    // -- panel -------------------------------------------------------
    toggleOpen() {
        this.state.open = !this.state.open;
        if (this.state.open) {
            this.state.minimized = false;
            this.focusInput();
        }
    }

    close() {
        this.state.open = false;
        this.state.minimized = false;
    }

    toggleMinimize() {
        this.state.minimized = !this.state.minimized;
        if (!this.state.minimized) {
            this.focusInput();
        }
    }

    openSettings() {
        if (this.state.settingsActionId) {
            this.action.doAction(this.state.settingsActionId);
        }
    }

    focusInput() {
        requestAnimationFrame(() => {
            if (this.inputRef.el) {
                this.inputRef.el.focus();
            }
        });
    }

    scrollDown() {
        requestAnimationFrame(() => {
            const el = this.messagesRef.el;
            if (el) {
                el.scrollTop = el.scrollHeight;
            }
        });
    }

    // -- chat --------------------------------------------------------
    async sendMessage(ev) {
        ev.preventDefault();
        const input = this.inputRef.el;
        const text = (input && input.value ? input.value : "").trim();
        if (!text || this.state.busy) {
            return;
        }
        this.state.messages.push({ role: "user", text });
        if (input) {
            input.value = "";
        }
        this.state.busy = true;
        this.scrollDown();
        try {
            const data = await this.postJson(MESSAGE_URL, { message: text });
            if (data && data.answer) {
                this.state.messages.push({ role: "assistant", text: data.answer });
            } else if (data && data.error) {
                this.state.messages.push({ role: "error", text: data.error });
            } else {
                this.state.messages.push({ role: "error", text: this.ui.error });
            }
        } catch (e) {
            this.state.messages.push({ role: "error", text: this.ui.error });
        }
        this.state.busy = false;
        this.scrollDown();
        this.focusInput();
    }
}

registry.category("main_components").add("EsyAiAssistant", { Component: EsyAiAssistant });
