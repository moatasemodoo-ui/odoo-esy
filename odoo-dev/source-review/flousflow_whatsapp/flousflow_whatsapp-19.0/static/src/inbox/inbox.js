/** @odoo-module **/

import { Component, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { formatConversationLabel } from "./phone_format";
import { attachmentContentUrl, audioFilename, chooseRecorderMimeType } from "./audio";

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const ALLOWED_FILE_TYPES = [
    "image/jpeg", "image/png", "application/pdf", "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "audio/ogg", "audio/mpeg", "audio/mp4",
    "audio/webm",
];
const MAX_RECORDING_SECONDS = 5 * 60;

export class WhatsappInbox extends Component {
    static template = "flousflow_whatsapp.WhatsappInbox";
    static props = { action: { type: Object, optional: true }, "*": true };

    setup() {
        this.inbox = useService("flousflowWhatsappInbox");
        this.notification = useService("notification");
        this.action = useService("action");
        this.busService = useService("bus_service");
        this.fileInput = useRef("fileInput");
        this.state = useState({
            loading: true,
            conversations: [],
            selected: null,
            messages: [],
            lock: { locked: false, owned_by_me: false },
            draft: "",
            attachment: null,
            sending: false,
            filter: "all",
            documentActions: [],
            recording: false,
            recordingSeconds: 0,
            recordingPreviewUrl: "",
            externalReplyDetected: false,
        });
        this.heartbeatTimer = null;
        this.refreshTimer = null;
        this.fallbackTimer = null;
        this.mediaRecorder = null;
        this.recordingStream = null;
        this.recordingTimer = null;
        this.cancelCurrentRecording = false;
        this.onRealtimeMessage = (payload) => this.handleRealtimeMessage(payload);
        this.busService.subscribe("flousflow_whatsapp.message", this.onRealtimeMessage);
        onWillStart(async () => {
            await this.loadConversations();
            this.fallbackTimer = setInterval(() => this.scheduleRealtimeRefresh(), 5000);
        });
        onWillUnmount(() => {
            this.busService.unsubscribe("flousflow_whatsapp.message", this.onRealtimeMessage);
            if (this.refreshTimer) clearTimeout(this.refreshTimer);
            if (this.fallbackTimer) clearInterval(this.fallbackTimer);
            this.cancelRecording();
            this.revokeRecordingPreview();
            this.cleanupLock();
        });
    }

    get filteredConversations() {
        if (this.state.filter === "unassigned") {
            return this.state.conversations.filter((item) => !item.assigned_user_id);
        }
        if (this.state.filter === "breached") {
            return this.state.conversations.filter((item) => item.sla_state === "breached");
        }
        return this.state.conversations;
    }

    get canSend() {
        return Boolean(
            this.state.selected && this.state.lock?.owned_by_me &&
            (this.state.draft.trim() || this.state.attachment) &&
            !this.state.sending && !this.state.recording
        );
    }

    conversationLabel(conversation) {
        return formatConversationLabel(
            conversation?.partner_id?.[1],
            conversation?.customer_display_name,
            conversation?.customer_phone_normalized,
        );
    }

    attachmentUrl(message) {
        return attachmentContentUrl(message?.attachment_id);
    }

    attachmentDownloadUrl(message) {
        const url = this.attachmentUrl(message);
        return url ? url.replace("download=false", "download=true") : "";
    }

    formatFileSize(bytes) {
        const size = Number(bytes || 0);
        if (!size) return "";
        if (size < 1024 * 1024) return `${Math.ceil(size / 1024)} KB`;
        return `${(size / (1024 * 1024)).toFixed(1)} MB`;
    }

    receiptIcon(message) {
        if (message.direction !== "outbound") return "";
        return { queued: "clock-o", sending: "clock-o", sent: "check", delivered: "check",
            read: "check", failed: "exclamation-triangle" }[message.state] || "";
    }

    receiptTitle(message) {
        return { queued: "Queued", sending: "Sending", sent: "Sent", delivered: "Delivered",
            read: "Read", failed: "Failed" }[message.state] || message.state;
    }

    get recordingTime() {
        const minutes = Math.floor(this.state.recordingSeconds / 60);
        const seconds = String(this.state.recordingSeconds % 60).padStart(2, "0");
        return `${minutes}:${seconds}`;
    }

    scheduleRealtimeRefresh(payload = null) {
        if (payload?.conversation_id && this.state.selected?.id &&
            payload.conversation_id !== this.state.selected.id) {
            this.refreshConversationList();
            return;
        }
        if (this.refreshTimer) {
            clearTimeout(this.refreshTimer);
        }
        this.refreshTimer = setTimeout(() => {
            this.refreshTimer = null;
            void this.refreshWorkspace();
        }, 100);
    }

    handleRealtimeMessage(payload) {
        const isSelectedExternalReply = Boolean(
            payload?.conversation_id === this.state.selected?.id &&
            payload?.direction === "outbound" &&
            payload?.source === "whatsapp_device"
        );
        if (isSelectedExternalReply && this.state.lock?.owned_by_me) {
            this.stopHeartbeat();
            this.state.lock = { ...this.state.lock, locked: false, owned_by_me: false };
            this.state.externalReplyDetected = true;
            this.notification.add(
                _t("A reply was sent from the WhatsApp phone. Review it before continuing; your draft was preserved."),
                { type: "warning", sticky: true },
            );
        }
        this.scheduleRealtimeRefresh(payload);
    }

    async refreshConversationList() {
        try {
            this.state.conversations = await this.inbox.loadConversations();
        } catch {
            // The fallback timer or next bus event retries without interrupting the agent.
        }
    }

    async refreshWorkspace() {
        try {
            const conversations = await this.inbox.loadConversations();
            this.state.conversations = conversations;
            if (this.state.selected?.id) {
                const selected = conversations.find((item) => item.id === this.state.selected.id);
                if (selected) {
                    this.state.selected = selected;
                    [this.state.messages, this.state.lock] = await Promise.all([
                        this.inbox.loadMessages(selected.id),
                        this.inbox.getLockInfo(selected.id),
                    ]);
                }
            }
        } catch {
            // Keep the current screen usable during a transient connection interruption.
        }
    }

    async openLead() {
        if (!this.state.selected?.id) return;
        try {
            const action = await this.inbox.openLead(this.state.selected.id);
            await this.action.doAction(action);
        } catch (error) {
            const message = error?.data?.message || error?.message ||
                _t("The CRM lead could not be opened.");
            this.notification.add(message, { type: "danger" });
        }
    }

    async openDocumentWizard(providerKey) {
        if (!this.state.selected?.id) return;
        try {
            const action = await this.inbox.openDocumentWizard(
                this.state.selected.id, providerKey
            );
            await this.action.doAction(action);
        } catch {
            this.notification.add(_t("The document could not be prepared for WhatsApp."), {
                type: "danger",
            });
        }
    }

    async loadConversations() {
        this.state.loading = true;
        try {
            this.state.conversations = await this.inbox.loadConversations();
            if (!this.state.selected && this.state.conversations.length) {
                await this.selectConversation(this.state.conversations[0]);
            }
        } catch {
            this.notification.add(_t("Could not load WhatsApp conversations."), { type: "danger" });
        } finally {
            this.state.loading = false;
        }
    }

    async selectConversation(conversation) {
        if (!conversation?.id) {
            return;
        }
        if (this.state.selected?.id === conversation.id) {
            return;
        }
        await this.cleanupLock();
        this.cancelRecording();
        this.revokeRecordingPreview();
        this.state.selected = conversation;
        this.state.messages = [];
        this.state.lock = { locked: false, owned_by_me: false };
        this.state.attachment = null;
        this.state.documentActions = [];
        this.state.externalReplyDetected = false;
        try {
            [this.state.messages, this.state.documentActions] = await Promise.all([
                this.inbox.loadMessages(conversation.id),
                this.inbox.loadDocumentActions(conversation.id),
            ]);
            try {
                await this.inbox.acquireLock(conversation.id);
            } catch {
                // Read access is intentional when another employee owns the lock.
            }
            this.state.lock = await this.inbox.getLockInfo(conversation.id);
            if (this.state.lock.owned_by_me) {
                this.startHeartbeat();
            }
        } catch {
            this.notification.add(_t("Could not open this WhatsApp conversation."), { type: "danger" });
        }
    }

    async claimConversation() {
        if (!this.state.selected?.id) {
            return;
        }
        try {
            this.state.lock = await this.inbox.claimConversation(this.state.selected.id);
            this.state.selected.assigned_user_id = [
                this.state.lock.assigned_user_id,
                this.state.lock.assigned_user_name,
            ];
            this.startHeartbeat();
        } catch {
            this.state.lock = await this.inbox.getLockInfo(this.state.selected.id);
            this.notification.add(_t("This conversation could not be assigned to you."), {
                type: "warning",
            });
        }
    }

    async resumeAfterExternalReply() {
        if (!this.state.selected?.id) return;
        try {
            await this.inbox.acquireLock(this.state.selected.id);
            this.state.lock = await this.inbox.getLockInfo(this.state.selected.id);
            this.state.externalReplyDetected = false;
            this.startHeartbeat();
        } catch (error) {
            const reason = error?.data?.message || error?.message ||
                _t("The conversation could not be reopened for replies.");
            this.notification.add(reason, { type: "warning" });
        }
    }

    startHeartbeat() {
        this.stopHeartbeat();
        this.heartbeatTimer = setInterval(async () => {
            if (!this.state.selected?.id) {
                this.stopHeartbeat();
                return;
            }
            try {
                await this.inbox.heartbeat(this.state.selected.id);
                this.state.lock = await this.inbox.getLockInfo(this.state.selected.id);
            } catch {
                this.stopHeartbeat();
                this.state.lock = await this.inbox.getLockInfo(this.state.selected.id);
            }
        }, 30000);
    }

    stopHeartbeat() {
        if (this.heartbeatTimer) {
            clearInterval(this.heartbeatTimer);
            this.heartbeatTimer = null;
        }
    }

    async cleanupLock() {
        this.stopHeartbeat();
        if (this.state?.selected && this.state.lock?.owned_by_me) {
            try {
                await this.inbox.releaseLock(this.state.selected.id);
            } catch {
                // Lease expiry remains the crash-safe fallback.
            }
        }
    }

    async onFileChange(event) {
        const file = event.target.files?.[0];
        event.target.value = "";
        if (!file) {
            return;
        }
        if (file.type.startsWith("video/") || !ALLOWED_FILE_TYPES.includes(file.type)) {
            this.notification.add(_t("Video or unsupported files cannot be sent."), { type: "warning" });
            return;
        }
        if (file.size > MAX_FILE_BYTES) {
            this.notification.add(_t("The file exceeds the 10 MB limit."), { type: "warning" });
            return;
        }
        this.state.attachment = {
            filename: file.name,
            mimetype: file.type,
            content: await this.fileToBase64(file),
        };
    }

    fileToBase64(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result).split(",", 2)[1]);
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });
    }

    removeAttachment() {
        this.state.attachment = null;
        this.revokeRecordingPreview();
    }

    async startRecording() {
        if (!this.state.lock?.owned_by_me || this.state.recording) return;
        if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
            this.notification.add(_t("Audio recording is not supported by this browser."), {
                type: "warning",
            });
            return;
        }
        const mimetype = chooseRecorderMimeType((candidate) => MediaRecorder.isTypeSupported(candidate));
        if (!mimetype) {
            this.notification.add(_t("No supported audio recording format is available."), {
                type: "warning",
            });
            return;
        }
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
            const recorder = new MediaRecorder(stream, { mimeType: mimetype, audioBitsPerSecond: 64000 });
            const chunks = [];
            this.cancelCurrentRecording = false;
            this.recordingStream = stream;
            this.mediaRecorder = recorder;
            recorder.addEventListener("dataavailable", (event) => {
                if (event.data?.size) chunks.push(event.data);
            });
            recorder.addEventListener("stop", async () => {
                this.stopRecordingTimer();
                this.stopRecordingTracks();
                this.state.recording = false;
                if (this.cancelCurrentRecording) return;
                const blob = new Blob(chunks, { type: recorder.mimeType || mimetype });
                if (!blob.size) {
                    this.notification.add(_t("The voice recording was empty."), { type: "warning" });
                    return;
                }
                if (blob.size > MAX_FILE_BYTES) {
                    this.notification.add(_t("The recording exceeds the 10 MB limit."), { type: "warning" });
                    return;
                }
                this.revokeRecordingPreview();
                this.state.recordingPreviewUrl = URL.createObjectURL(blob);
                this.state.attachment = {
                    filename: audioFilename(blob.type),
                    mimetype: blob.type,
                    content: await this.fileToBase64(blob),
                };
            }, { once: true });
            recorder.start(1000);
            this.state.recording = true;
            this.state.recordingSeconds = 0;
            this.recordingTimer = setInterval(() => {
                this.state.recordingSeconds += 1;
                if (this.state.recordingSeconds >= MAX_RECORDING_SECONDS) this.stopRecording();
            }, 1000);
        } catch (error) {
            this.cleanupRecording();
            const denied = error?.name === "NotAllowedError" || error?.name === "SecurityError";
            this.notification.add(
                denied ? _t("Microphone permission was denied.") : _t("The microphone could not be started."),
                { type: "danger" },
            );
        }
    }

    toggleRecording() {
        if (this.state.recording) this.stopRecording();
        else void this.startRecording();
    }

    stopRecording() {
        if (this.mediaRecorder?.state === "recording") this.mediaRecorder.stop();
    }

    cancelRecording() {
        if (!this.state.recording && !this.mediaRecorder) return;
        this.cancelCurrentRecording = true;
        if (this.mediaRecorder?.state === "recording") this.mediaRecorder.stop();
        this.cleanupRecording();
    }

    cleanupRecording() {
        this.stopRecordingTimer();
        this.stopRecordingTracks();
        this.mediaRecorder = null;
        if (this.state) {
            this.state.recording = false;
            this.state.recordingSeconds = 0;
        }
    }

    stopRecordingTimer() {
        if (this.recordingTimer) clearInterval(this.recordingTimer);
        this.recordingTimer = null;
    }

    stopRecordingTracks() {
        for (const track of this.recordingStream?.getTracks?.() || []) track.stop();
        this.recordingStream = null;
    }

    revokeRecordingPreview() {
        if (this.state?.recordingPreviewUrl) URL.revokeObjectURL(this.state.recordingPreviewUrl);
        if (this.state) this.state.recordingPreviewUrl = "";
    }

    async sendMessage() {
        if (!this.canSend) {
            return;
        }
        const payload = {
            conversation_id: this.state.selected.id,
            client_idempotency_key: crypto.randomUUID(),
            body: this.state.draft.trim(),
            message_type: this.state.attachment
                ? (this.state.attachment.mimetype.startsWith("image/") ? "image" :
                    this.state.attachment.mimetype.startsWith("audio/") ? "audio" : "document")
                : "text",
            ...this.state.attachment,
        };
        this.state.sending = true;
        try {
            await this.inbox.send(payload);
            this.state.draft = "";
            this.state.attachment = null;
            this.revokeRecordingPreview();
            this.state.messages = await this.inbox.loadMessages(this.state.selected.id);
        } catch (error) {
            const reason = error?.data?.message || error?.message ||
                _t("Message was not queued. Your draft was preserved.");
            this.notification.add(reason, {
                type: "danger",
            });
        } finally {
            this.state.sending = false;
        }
    }
}

registry.category("actions").add("flousflow_whatsapp.inbox", WhatsappInbox);
