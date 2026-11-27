# Odoo.Esy

نظام إدارة أعمال موحّد عربي أولاً للشركات الصغيرة والمتوسطة: المبيعات
والمحاسبة والمخزون والواتساب والموارد البشرية تشارك نفس البيانات ونفس
العملاء، بواجهة عربية وإنجليزية كاملة RTL/LTR، يعمل سحابياً باشتراك أو
على خادم العميل، ومتعدد الشركات.

One unified, Arabic-first business system for SMEs — Sales, Accounting,
Inventory, WhatsApp and HR sharing the same data and customers.

## ابدأ من هنا — Start here

**دليل التثبيت الكامل: [`README-INSTALL.md`](README-INSTALL.md)**
(نموذجا التشغيل، المتطلبات، التثبيت من نسخة نظيفة، الإعداد الأولي،
الـ Reverse Proxy، النسخ الاحتياطي، التحديث والتراجع).

```bash
git clone <ODOO_ESY_REPO_URL> odoo-esy-<client-slug>
cd odoo-esy-<client-slug>
cp .env.example .env        # املأ كل أسرار CHANGE_ME — لا تلتزم .env أبداً
./tools/preflight.sh        # فحص مسبق: يفشل قبل الإقلاع بدل أن يفشل بعده
docker compose up -d db
./tools/install-modules.sh # يثبت الوحدات الأساسية (ويتخطى ZATCA بأمان إن لزم)
docker compose up -d
curl -s http://127.0.0.1:8069/web/version
```

للواتساب (اختياري، بعد استنساخ الموصّل إلى `./connector`):

```bash
docker compose --profile whatsapp up -d --build
```

## ⚠️ قبل أي نشر لعميل حقيقي

1. **دوّر الأسرار المسرّبة سابقاً** — راجع
   [`SECURITY-ROTATION-CHECKLIST.md`](SECURITY-ROTATION-CHECKLIST.md)
   والتفاصيل في [`SECURITY_ROTATION.md`](SECURITY_ROTATION.md).
   حذف الملفات من الشجرة لا يُبطل الأسرار، ولا يعيد كتابة تاريخ Git.
2. **هذا أول اختبار حقيقي** — الملفات لم تُشغَّل فعلياً من قبل في بيئة
   الإعداد (انظر `README-INSTALL.md` §9). نفّذ أول نشر تجريبي كامل
   وسجّل نتائجه في `docs/FIRST-DEPLOYMENT-CHECKLIST.md` قبل أي عميل حي.
3. **لا تصدر فواتير ZATCA** قبل تأكيد عمل `flousflow_zatca` — إن ظهر
   ملف `zatca-skipped.log` بعد التثبيت فالوحدة لم تُثبَّت.

## الإصلاحات الحرجة — 2026-11-27

راجع [`FIXES-2026-11-27.md`](FIXES-2026-11-27.md): ربط المنفذ على
`127.0.0.1` فقط، و`list_db = False`، وموصل الواتساب اختياري عبر
profile، وتثبيت إصدارات الصور (`odoo:19.0-20261123`، `postgres:16.16`)،
وسكربتا `tools/preflight.sh` و`tools/install-modules.sh`.

## البنية

| المسار | ماذا فيه |
|---|---|
| `docker-compose.yml` | خدمات `web` (Odoo) و`db` (PostgreSQL) و`connector` (واتساب، اختياري) |
| `odoo.conf` | إعدادات خادم Odoo — بلا أسرار وبلا `db_*` (تأتي من البيئة) |
| `.env.example` | قالب الأسرار — انسخه إلى `.env` ولا تلتزمه |
| `odoo-dev/custom-addons/` | وحدات Odoo.Esy المخصصة (30 وحدة، 10 منها في التثبيت الأول) |
| `docs/` | دليل النشر التجريبي الأول وإجراء التحديث |
| `tools/` | `preflight.sh` و`install-modules.sh` و`check_translations.py` |
| `maintenance/` | وضع الصيانة (Nginx + صفحة صيانة + إعادة الفتح) |
