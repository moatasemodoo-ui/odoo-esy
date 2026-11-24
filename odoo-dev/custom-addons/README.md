# WhatsApp Business for Odoo 19 Community

This add-on connects Odoo Community directly to Meta's official WhatsApp Business Cloud API. It is an independent Community add-on, not Odoo Enterprise source code.

## Features

- Conversation inbox linked to Odoo contacts, with inbound messages recorded in the conversation chatter.
- Outgoing free-form text replies while the 24-hour customer service window is open.
- Approved template import from the WhatsApp Business Account and template sending with positional body variables.
- Delivery, read, failed, and sent status updates from Meta webhooks.
- An inbox-style conversation board with the latest-message preview, message history, and close/reopen controls.
- A **New Conversation** action that opens a chat for a selected Odoo contact or manually entered international number.
- WhatsApp buttons on contacts, sales orders, invoices/bills, purchase orders, CRM leads, project tasks, and delivery orders.
- Create and edit template drafts in Odoo, submit them to Meta for review, and sync approval status.
- Webhook verification, optional `X-Hub-Signature-256` validation, and duplicate inbound message protection.
- Connection test and webhook URL in Odoo Settings.

Images, documents, audio, interactive template components, campaigns/bulk sending, and multi-WABA routing are not implemented in this release.

## Meta and Odoo setup

1. In Meta for Developers, create a Business app and add the WhatsApp product. Connect a WhatsApp Business Account and register the sending phone number. Personal WhatsApp numbers are not supported by the Cloud API unless properly migrated/onboarded through Meta.
2. Create a System User access token with the required WhatsApp Business permissions (`whatsapp_business_messaging` and `whatsapp_business_management`) and access to the WABA/phone number. Keep the token private.
3. Copy this add-on folder into Odoo's `custom-addons` folder. In **Apps**, click **Update Apps List**, search for **WhatsApp Business**, and install it.
4. Open **Settings → WhatsApp**. Enter the Phone Number ID, WhatsApp Business Account ID (WABA ID), access token, API version and a private Webhook Verify Token. Use **Test Connection**.
5. In the Meta app's Webhooks configuration, choose `whatsapp_business_account`, set the callback URL displayed by Odoo, enter the same Verify Token, and subscribe to the `messages` field. Enter the Meta App Secret in Odoo; inbound POST requests are rejected until signature validation is configured.
6. The webhook host must be publicly reachable through valid HTTPS. `localhost` cannot receive webhook callbacks from Meta. Make sure the proxy forwards `/whatsapp/webhook` to Odoo.
7. Use **Sync Templates** in Settings. Approved templates appear under **WhatsApp → Approved Templates**. Use a template to start a new conversation or contact a customer after the 24-hour service window; free-form replies are accepted only during the window after an inbound customer message.

API message costs, template approval, business verification and Meta account eligibility are controlled by Meta. Outgoing messages are sent only when an Odoo user explicitly presses Send.

## دليل سريع بالعربية

هذه إضافة مستقلة لـ Odoo Community 19 تتصل مباشرة بواجهة Meta الرسمية. تطبيق واتساب المدمج من Odoo موثق كميزة Enterprise؛ هذه الإضافة توفر وظائف أساسية مشابهة باستخدام Cloud API.

1. أنشئ تطبيق أعمال في Meta for Developers، وأضف منتج WhatsApp، ثم جهّز حساب WhatsApp Business ورقم الهاتف.
2. أنشئ System User token بصلاحيات `whatsapp_business_messaging` و`whatsapp_business_management`. احتفظ بالرمز سرياً ولا ترسله في المحادثة.
3. انسخ مجلد `whatsapp_connector` إلى `custom-addons`، ثم من **Apps** اختر **Update Apps List** وثبّت **WhatsApp Business**.
4. افتح **Settings → WhatsApp**، وأدخل Phone Number ID وWABA ID ورمز الوصول ورمز التحقق وإصدار API. اضغط **Test Connection**.
5. استخدم رابط Webhook الظاهر في الإعدادات داخل Meta، وأدخل الرمز نفسه واشترك في `messages`. أدخل Meta App Secret في أودو؛ يستلزم استقبال الرسائل Webhook عاماً عبر HTTPS والتحقق من التوقيع.
6. اضغط **Sync Templates** لاستيراد القوالب، ثم أرسل قالباً معتمداً لبدء محادثة أو للتواصل بعد انتهاء نافذة خدمة العميل.

لإظهار الواجهة بالعربية، فعّل اللغة العربية في أودو واخترها من تفضيل لغة المستخدم. الواجهة الإنجليزية هي اللغة الأصلية للإضافة.
# WhatsApp buttons in business forms

The WhatsApp action is available from Contacts, Sales Orders, Invoices/Bills,
Purchase Orders, CRM Leads, Project Tasks, and Delivery Orders. Each action
opens the full shared conversation in a dialog for the record's customer or
vendor. The dialog shows the complete WhatsApp message history and provides a
reply action. The partner must have a phone number. The Conversations menu
opens an inbox board with the latest message preview and an **Open Chat** action
on each record.

When the customer has messaged the business in the last 24 hours, the composer
opens in free-form text mode when the reply action is selected. Otherwise it
opens with approved Meta templates, in line with WhatsApp's customer-service
window.

Templates can be added and edited under **WhatsApp → Message Templates**.
Submit drafts from the template form to Meta; Meta decides whether to approve
them. Only approved templates are available for sending. Include example values
for every numbered variable such as `{{1}}` and `{{2}}`.

Templates can use a PDF document header. Set the header to **PDF document**,
attach a valid sample PDF, enter the Meta App ID in WhatsApp Settings, then
submit the template. This sample is for Meta's template review. A Template Rule
can select a generated Odoo report, such as an invoice, to send as the real
customer-specific PDF.

For business documents, configure **WhatsApp → Template Rules** once per
Odoo model. Select an approved template and the matching PDF report, then map
each template variable to an Odoo field path. For example, an `sale.order`
template can map `{{1}}` to `name`, `{{2}}` to `amount_total`, and `{{3}}` to
`invoice_ids.amount_residual`. Opening WhatsApp from that document preselects
the rule, fills the values, and sends the selected report as the document header.

تظهر أزرار واتساب في جهات الاتصال وأوامر البيع والفواتير والمشتريات والعملاء
المحتملين ومهام المشاريع والتسليمات. تفتح الأزرار نافذة المحادثة الكاملة مع سجل
الرسائل وزر الرد. تعرض شاشة **صندوق الوارد** المحادثات مع آخر رسالة وزر **فتح
المحادثة**. يمكن إنشاء القوالب
وتعديلها من **واتساب → قوالب الرسائل** ثم إرسال المسودة إلى Meta للمراجعة؛ ولا
يمكن الإرسال إلا بعد اعتماد Meta للقالب. أضف قيمة نموذجية لكل متغير مثل `{{1}}`.
يمكن أيضاً اختيار ترويسة **ملف PDF** وإرفاق ملف نموذجي لإرساله إلى Meta عند
مراجعة القالب. أما الفاتورة الفعلية فتُحدد كتقرير في قاعدة القالب وترسل للعميل
كمرفق خاص بمستنده.

لإرسال أمر بيع أو فاتورة برسالة مخصصة، افتح **واتساب → قواعد القوالب** وأنشئ
قاعدة لنوع المستند، ثم اختر القالب المعتمد وتقرير PDF واربط كل متغير بحقل أودو.
مثال أمر البيع: `name` لرقم الطلب، و`amount_total` للإجمالي، و
`invoice_ids.amount_residual` لمجموع الرصيد المتبقي. زر واتساب في المستند يملأ
القيم تلقائياً ويرفق التقرير المحدد عند الإرسال.
