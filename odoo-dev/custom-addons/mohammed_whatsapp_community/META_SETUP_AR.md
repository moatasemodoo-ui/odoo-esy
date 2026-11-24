# إعداد Meta لتسجيل عملائك

> هذا المستند يجهز المطور/مالك المنتج. لا يكفي امتلاك Meta App ووجود API تجريبي وحده لإتاحة Embedded Signup لكل العملاء.

## 1) إعداد التطبيق

- افتح Meta for Developers واختر تطبيق المنتج.
- أضف WhatsApp Business Platform.
- جهّز Facebook Login for Business.
- أنشئ Configuration جديدة من نوع WhatsApp Embedded Signup v4.
- سجّل المنتجات والصلاحيات المطلوبة حسب تدفق Embedded Signup الذي يعرضه Meta حاليًا.
- خزّن App ID وApp Secret وConfiguration ID في إعدادات الإضافة على الخادم فقط.
- أضف Partner Solution ID إذا كان مطلوبًا لنوع اعتماد Tech Provider الخاص بك.

## 2) متطلبات التسجيل التجاري

قبل السماح لعملائك باستخدام زر Connect with Meta، أكمل متطلبات Meta المطبقة على Tech Providers/Solution Partners، توثيق Business Portfolio، App Review، وAdvanced Access للصلاحيات التي يطلبها التدفق. شروط Meta ومسار الموافقات قد تختلف بحسب نموذج الشراكة.

## 3) إعداد Webhook

- App Dashboard → Webhooks → WhatsApp Business Account.
- إعداد عنوان Webhook عام على HTTPS وربط حقل `messages`.
- تأكد من أن Webhook يمكنه استقبال تحدي GET وPOST من Meta.
- بعد اتصال العميل، تحاول الإضافة إعداد اشتراك WABA مع callback override لعنوان قاعدة العميل. بعض أنواع إشعارات التطبيق/القوالب قد تستمر على App-level callback ويجب إعدادها ومراقبتها في لوحة Meta.

## 4) Graph API

النسخة الافتراضية في هذا الإصدار `v26.0` وفق جدول إصدارات Meta المنشور في 2026-11-18. يمكن تغييرها من إعدادات الإضافة عند الحاجة.

## 5) اختبار آمن

ابدأ بقاعدة Odoo تجريبية ورقم اختبار معتمد من Meta. اختبر إكمال التسجيل، استلام webhook، رسالة inbound، رسالة outbound داخل نافذة 24 ساعة، وتحديث delivered/read/failed قبل أي بيع أو نشر.


## 6) نطاقات تسجيل الدخول

أضف نطاقات صفحات Odoo التي ستعرض نافذة Embedded Signup إلى إعدادات Facebook Login for Business الخاصة بتطبيقك، وفق حقول Allowed Domains for the JavaScript SDK وValid OAuth Redirect URIs التي تظهر في لوحة Meta. استخدام نطاق موحد لبوابة تسجيل مركزي قد يكون أنسب عند توزيع المنتج على عدد كبير من العملاء.


## سلوك زر الربط في الإصدار 19.0.1.0.2
- زر الربط موجود داخل شاشة إعدادات Odoo.
- يفتح Facebook Login / WhatsApp Embedded Signup كنافذة منبثقة، ولا ينتقل المستخدم إلى صفحة HTML مستقلة.
- بعد اكتمال التسجيل، يستقبل Odoo رمز التفويض وبيانات WABA ورقم الهاتف ثم يكمل تبادل الرمز والاشتراك في Webhook على الخادم.
- يتطلب نجاح التدفق إعداد Embedded Signup v4 وOAuth وApp Review والصلاحيات الصحيحة في تطبيق Meta.
