(function () {
    "use strict";
    const configNode = document.getElementById("mwc-meta-config");
    const config = configNode ? {
        appId: configNode.dataset.appId,
        configId: configNode.dataset.configId,
        solutionId: configNode.dataset.solutionId,
        version: configNode.dataset.version,
        csrfToken: configNode.dataset.csrfToken,
    } : {};
    const button = document.getElementById("mwc-meta-connect");
    const statusBox = document.getElementById("mwc-meta-status");
    let signupResult = null;
    let authCode = null;
    let submitting = false;

    function status(message, isError) {
        statusBox.textContent = message;
        statusBox.className = "mt-3 " + (isError ? "text-danger" : "text-success");
    }

    async function finishIfReady() {
        if (!authCode || !signupResult || submitting) return;
        const wabaId = signupResult.waba_id;
        const phoneNumberId = signupResult.phone_number_id;
        if (!wabaId || !phoneNumberId) {
            status("Meta did not return a WABA ID or Phone Number ID.", true);
            return;
        }
        submitting = true;
        button.disabled = true;
        status("Completing secure connection with Meta…", false);
        try {
            const response = await fetch("/mwc/whatsapp/complete_signup", {
                method: "POST",
                credentials: "same-origin",
                headers: { "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "X-Requested-With": "XMLHttpRequest" },
                body: new URLSearchParams({
                    csrf_token: config.csrfToken || "",
                    payload: JSON.stringify({ code: authCode, waba_id: wabaId, phone_number_id: phoneNumberId })
                })
            });
            const result = await response.json();
            if (!response.ok || !result.success) throw new Error(result.error || "Meta connection failed.");
            status("Connected successfully: " + (result.phone_number || "WhatsApp number") + ". You can return to Odoo.", false);
        } catch (error) {
            status(error.message || "Could not complete the connection.", true);
            button.disabled = false;
        } finally {
            submitting = false;
            authCode = null;
        }
    }

    window.addEventListener("message", function (event) {
        if (!["https://www.facebook.com", "https://web.facebook.com"].includes(event.origin)) return;
        const payload = event.data || {};
        if (payload.type !== "WA_EMBEDDED_SIGNUP") return;
        const data = payload.data || {};
        const eventName = data.event || payload.event;
        if (eventName === "FINISH" || eventName === "FINISH_ONLY_WABA") {
            signupResult = {
                waba_id: data.waba_id || data.wabaId,
                phone_number_id: data.phone_number_id || data.phoneNumberId
            };
            finishIfReady();
        } else if (eventName === "CANCEL") {
            status("You cancelled the Meta signup flow.", true);
        } else if (eventName === "ERROR") {
            status("Meta reported an error during signup.", true);
        }
    });

    window.fbAsyncInit = function () {
        FB.init({ appId: config.appId, cookie: true, xfbml: false, version: config.version || "v26.0" });
        button.disabled = false;
    };

    const sdk = document.createElement("script");
    sdk.async = true;
    sdk.defer = true;
    sdk.crossOrigin = "anonymous";
    sdk.src = "https://connect.facebook.net/en_US/sdk.js";
    document.head.appendChild(sdk);

    button.disabled = true;
    button.addEventListener("click", function () {
        if (!window.FB) {
            status("Meta SDK is not loaded. Check the network and try again.", true);
            return;
        }
        signupResult = null;
        authCode = null;
        status("Opening Meta signup…", false);
        FB.login(function (response) {
            if (response && response.authResponse && response.authResponse.code) {
                authCode = response.authResponse.code;
                finishIfReady();
            } else {
                status("Meta did not return an authorization code. Review the app configuration and permissions.", true);
            }
        }, {
            config_id: config.configId,
            response_type: "code",
            override_default_response_type: true,
            auth_type: "rerequest",
            extras: config.solutionId ? { setup: { solutionID: config.solutionId } } : {}
        });
    });
})();
