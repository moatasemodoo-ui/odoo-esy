/** @odoo-module **/

import { Component, onMounted, onWillUnmount, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const SDK_URL = "https://connect.facebook.net/en_US/sdk.js";

export class MwcMetaConnect extends Component {
    static template = "mohammed_whatsapp_community.MetaConnect";
    static props = { ...standardFieldProps };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({ ready: false, busy: true, connected: false });
        this.settings = null;
        this.authCode = null;
        this.signupData = null;
        this.submitting = false;
        this.onMessage = this.onMessage.bind(this);
        this.loadError = null;

        onWillStart(async () => {
            try {
                this.settings = await this.orm.call(
                    "mwc.whatsapp.config",
                    "get_embedded_signup_settings",
                    [],
                    {}
                );
                await this.loadFacebookSdk();
            } catch (error) {
                this.loadError = error;
            } finally {
                this.state.busy = false;
            }
        });

        onMounted(() => window.addEventListener("message", this.onMessage));
        onWillUnmount(() => window.removeEventListener("message", this.onMessage));
    }

    loadFacebookSdk() {
        return new Promise((resolve, reject) => {
            const init = () => {
                try {
                    if (!window.FB) {
                        reject(new Error("Meta SDK is not available."));
                        return;
                    }
                    const key = "__mwc_fb_app_" + this.settings.app_id;
                    if (!window[key]) {
                        window.FB.init({
                            appId: this.settings.app_id,
                            cookie: true,
                            xfbml: false,
                            version: this.settings.graph_api_version || "v26.0",
                        });
                        window[key] = true;
                    }
                    this.state.ready = true;
                    resolve();
                } catch (error) {
                    reject(error);
                }
            };

            if (window.FB) {
                init();
                return;
            }

            const existing = document.querySelector('script[data-mwc-facebook-sdk="1"]');
            if (existing) {
                window.fbAsyncInit = init;
                existing.addEventListener("error", () => reject(new Error("Could not load the Meta SDK.")), { once: true });
                return;
            }

            window.fbAsyncInit = init;
            const script = document.createElement("script");
            script.async = true;
            script.defer = true;
            script.crossOrigin = "anonymous";
            script.dataset.mwcFacebookSdk = "1";
            script.src = SDK_URL;
            script.onerror = () => reject(new Error("Could not load the Meta SDK. Check the internet connection and domain configuration."));
            document.head.appendChild(script);
        });
    }

    notifyError(error, title = "WhatsApp connection") {
        const message = error?.message || String(error || "Unknown error");
        this.notification.add(message, { title, type: "danger", sticky: true });
    }

    onMessage(event) {
        let host;
        try {
            host = new URL(event.origin).hostname;
        } catch {
            return;
        }
        if (host !== "facebook.com" && !host.endsWith(".facebook.com")) return;

        let payload = event.data;
        if (typeof payload === "string") {
            try { payload = JSON.parse(payload); } catch { return; }
        }
        if (!payload || payload.type !== "WA_EMBEDDED_SIGNUP") return;

        const data = payload.data || {};
        const eventName = payload.event || data.event;

        if (eventName === "FINISH" || eventName === "FINISH_ONLY_WABA") {
            this.signupData = {
                waba_id: data.waba_id || data.wabaId || data.whatsapp_business_account_id,
                phone_number_id: data.phone_number_id || data.phoneNumberId,
            };
            this.finishIfReady();
        } else if (eventName === "CANCEL") {
            this.state.busy = false;
            this.state.connected = false;
            this.notification.add("تم إلغاء ربط حساب WhatsApp.", { type: "warning" });
        } else if (eventName === "ERROR") {
            this.state.busy = false;
            this.notifyError(new Error("أبلغت Meta عن خطأ أثناء تسجيل الحساب. راجع إعدادات Embedded Signup والصلاحيات."));
        }
    }

    async onConnect() {
        if (!this.state.ready || this.state.busy) return;
        this.authCode = null;
        this.signupData = null;
        this.submitting = false;
        this.state.busy = true;

        try {
            window.FB.login((response) => {
                const code = response?.authResponse?.code || response?.code;
                if (code) {
                    this.authCode = code;
                    this.finishIfReady();
                } else {
                    this.state.busy = false;
                    this.notifyError(new Error(
                        "لم تُرجع Meta رمز التفويض. تحقق من إعداد Facebook Login for Business وConfiguration ID والصلاحيات، ثم جرّب مجددًا."
                    ));
                }
            }, {
                config_id: this.settings.config_id,
                response_type: "code",
                override_default_response_type: true,
                auth_type: "rerequest",
                extras: this.settings.solution_id
                    ? { setup: { solutionID: this.settings.solution_id } }
                    : { setup: {} },
            });
        } catch (error) {
            this.state.busy = false;
            this.notifyError(error);
        }
    }

    async finishIfReady() {
        if (!this.authCode || !this.signupData || this.submitting) return;
        const { waba_id, phone_number_id } = this.signupData;
        if (!waba_id || !phone_number_id) {
            this.state.busy = false;
            this.notifyError(new Error("لم ترجع Meta معرّف حساب WhatsApp أو معرّف رقم الهاتف."));
            return;
        }

        this.submitting = true;
        try {
            const result = await this.orm.call(
                "mwc.whatsapp.config",
                "complete_embedded_signup",
                [this.authCode, waba_id, phone_number_id],
                {}
            );
            this.state.connected = true;
            this.notification.add(
                "تم ربط رقم WhatsApp " + (result.phone_number || "") + " بنجاح.",
                { title: "WhatsApp", type: "success", sticky: false }
            );
        } catch (error) {
            this.notifyError(error, "تعذر إكمال ربط WhatsApp");
        } finally {
            this.authCode = null;
            this.signupData = null;
            this.submitting = false;
            this.state.busy = false;
        }
    }
}

registry.category("fields").add("mwc_meta_connect", {
    component: MwcMetaConnect,
    displayName: "Connect WhatsApp with Meta",
    supportedTypes: ["boolean"],
});
