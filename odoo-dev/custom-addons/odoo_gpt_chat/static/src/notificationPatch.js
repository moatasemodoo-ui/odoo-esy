/** @odoo-module */
import { MainComponentsContainer } from "@web/core/main_components_container"
import { session } from "@web/session";
import { patch } from "@web/core/utils/patch";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";
import { onMounted } from "@odoo/owl";


patch(MainComponentsContainer.prototype, {
    setup() {
        super.setup(...arguments);
        const body = document.getElementsByTagName('head')[0];

        onMounted(async () => {
            const chatbot = await rpc("/get/chatbot");
            const body = document.body || document.head;
            if (!chatbot) {
                // No chatbot configured: do not show the promotional
                // floating button. The real Whisperchat widget is
                // loaded only when a chatbot is configured (see below).
                return;
            }
            if (chatbot) {
                const script = document.createElement("script");
                // script.id = "whisperchat-ai";
                script.type = "text/javascript";
                script.src = "https://widget.whisperchat.ai/embed.js";
                script.id = chatbot.id;
                // // script.defer = true;
                const chatScript = document.getElementById(chatbot);
                if (chatScript && chatScript.length > 0) {
                    return;
                } else {
                    if (chatbot.front_end && chatbot.back_end) {
                        if (session.is_frontend) {
                            if (window.self !== window.top) {
                                return;
                            } else {
                                body.appendChild(script);
                            }
                        } else {
                            body.appendChild(script);
                        }
                    } else {
                        if (chatbot.front_end) {
                            if (session.is_frontend) {
                                body.appendChild(script);
                            }
                        }
                        if (chatbot.back_end) {
                            if (!Boolean(session.is_frontend)) {
                                body.appendChild(script);
                            }
                        }
                    }

                }
            }
        })
    },
})