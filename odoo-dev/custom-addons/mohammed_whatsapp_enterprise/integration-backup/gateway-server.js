const express = require("express");
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");
const { Client, LocalAuth } = require("whatsapp-web.js");
const qrcode = require("qrcode-terminal");

const app = express();
app.use(express.json({ limit: "1mb" }));

const PORT = 3001;
const CHROME_PATH = "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe";
const KEY_FILE = path.join(__dirname, "gateway.key");

if (!fs.existsSync(CHROME_PATH)) {
    throw new Error("Chrome not found: " + CHROME_PATH);
}

// إنشاء مفتاح سري محلي وإعادة استخدامه عند التشغيل التالي
let API_KEY;

if (fs.existsSync(KEY_FILE)) {
    API_KEY = fs.readFileSync(KEY_FILE, "utf8").trim();
} else {
    API_KEY = crypto.randomBytes(32).toString("hex");
    fs.writeFileSync(KEY_FILE, API_KEY, { flag: "wx" });
}

let connected = false;
const messages = [];
const seen = new Set();

const client = new Client({
    authStrategy: new LocalAuth({
        clientId: "odoo19",
        dataPath: path.join(__dirname, "whatsapp-session")
    }),
    puppeteer: {
        executablePath: CHROME_PATH,
        headless: false,
        args: ["--disable-dev-shm-usage"]
    }
});

function authorize(req, res, next) {
    if (req.headers["x-api-key"] !== API_KEY) {
        return res.status(401).json({ error: "Unauthorized" });
    }
    next();
}

function saveMessage(msg) {
    const id = msg.id?._serialized;

    if (id && seen.has(id)) return;
    if (id) seen.add(id);

    if (msg.from === "status@broadcast") return;

    const item = {
        id: id || crypto.randomUUID(),
        from: msg.from || "",
        to: msg.to || "",
        body: msg.body || "",
        type: msg.type || "unknown",
        timestamp: Number(msg.timestamp) || Math.floor(Date.now() / 1000),
        fromMe: Boolean(msg.fromMe)
    };

    messages.push(item);

    // إبقاء آخر 5000 رسالة في الذاكرة مؤقتًا
    if (messages.length > 5000) messages.shift();

    console.log(
        item.fromMe ? "Outgoing message observed" : "Incoming message observed",
        item.from,
        item.type
    );
}

client.on("qr", (qr) => {
    console.log("\nامسح رمز QR من تطبيق WhatsApp Business:");
    qrcode.generate(qr, { small: true });
});

client.on("authenticated", () => {
    console.log("WhatsApp authenticated");
});

client.on("ready", () => {
    connected = true;
    console.log("WhatsApp connected successfully");
});

client.on("auth_failure", (error) => {
    connected = false;
    console.error("Authentication failed:", error);
});

client.on("disconnected", (reason) => {
    connected = false;
    console.log("WhatsApp disconnected:", reason);
});

client.on("message_create", saveMessage);

app.get("/health", (req, res) => {
    res.json({
        service: "Odoo WhatsApp Gateway",
        running: true,
        connected
    });
});

app.get("/status", authorize, (req, res) => {
    res.json({ connected });
});

app.get("/messages", authorize, (req, res) => {
    const after = Number(req.query.after || 0);

    if (!Number.isFinite(after)) {
        return res.status(400).json({ error: "Invalid timestamp" });
    }

    res.json({
        messages: messages.filter(m => m.timestamp > after)
    });
});

app.post("/send", authorize, async (req, res) => {
    try {
        if (!connected) {
            return res.status(503).json({
                error: "WhatsApp is not connected"
            });
        }

        const phone = String(req.body.phone || "").replace(/\D/g, "");
        const text = String(req.body.message || "").trim();

        if (!phone || !text) {
            return res.status(400).json({
                error: "Phone and message are required"
            });
        }

        const number = await client.getNumberId(phone);

        if (!number) {
            return res.status(404).json({
                error: "WhatsApp number not found"
            });
        }

        const sent = await client.sendMessage(number._serialized, text);

        res.json({
            success: true,
            messageId: sent.id._serialized
        });
    } catch (error) {
        console.error("Send error:", error.message);
        res.status(500).json({
            error: "Message sending failed"
        });
    }
});

app.listen(PORT, "127.0.0.1", () => {
    console.log("Gateway running at http://127.0.0.1:" + PORT);
    console.log("Private API key saved in gateway.key");
});

client.initialize().catch(error => {
    console.error("WhatsApp startup error:", error);
});