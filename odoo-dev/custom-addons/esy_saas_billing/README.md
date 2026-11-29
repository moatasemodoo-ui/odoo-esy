# ESY SaaS Billing

Billing layer for the Odoo.Esy SaaS system (Odoo 19 Community).
Depends on `esy_saas`, `sale`, `account`. Runs in the **master
database only** — each client keeps their own separate database.

## The owner defines the plans — not the code

**No price, trial length, or plan value is hardcoded anywhere in
this module.** Every amount is read from the linked
`esy.saas.plan` record at the moment it is needed:

- Invoice line price → `plan.price_monthly`
- Stripe charge currency and amount → `plan.currency_id` + `plan.price_monthly`
- (Trial length `plan.trial_days` is used by `esy_saas`, not by billing.)

The owner adds, deletes, or edits any plan from the UI
(**SaaS → Plans**) at any time, and billing follows whatever the
record says. The amounts 149 / 299 / 499 SAR that appear in the
design spec are only the *initial default plans* created by
`esy_saas` data — they are data, not code, and the owner can
change them freely.

## What it does

### Monthly invoicing (cron, daily)

`esy_saas_billing_cron_invoices` → `esy.saas.subscription._cron_create_invoices()`:
for every subscription in state `active` with
`next_invoice_date <= today`, creates one **DRAFT** customer invoice
(`account.move`, `out_invoice`) in the master database — draft on
purpose, so the admin reviews it before posting. One line: plan
name + billing month, quantity 1, unit price = `plan.price_monthly`.
Due date = today + grace days (Settings). Then `payment_state` →
`unpaid` and `next_invoice_date` moves one month forward (from the
later of the old date and today, so a missed month never triggers
an immediate second invoice). A failure on one subscription is
logged and never stops the cron for the others.

The customer (`res.partner`) is resolved/created on demand on the
client (`esy.saas.client.partner_id`, added here as an `_inherit`):
first by matching `contact_email`, otherwise a new company partner
with the client's name, e-mail and phone.

### Overdue follow-up (cron, daily)

`esy_saas_billing_cron_overdue` → `_cron_check_overdue()`: a
subscription with an unpaid (`not_paid` / `partial`) invoice whose
`invoice_date_due` is past becomes `payment_state = overdue`. If the
delay exceeds the grace days (Settings, default 7), the client is
suspended via `esy_saas` (`client.action_suspend()`); a failure
there is logged, not fatal.

### Stripe

- **Checkout:** `GET/POST /esy_saas_billing/stripe/checkout?subscription_id=<id>`
  (button "الدفع عبر Stripe" on the subscription form). Creates a
  Stripe Checkout Session (`mode=subscription`, monthly recurring)
  via `requests` to `api.stripe.com` and redirects the visitor to
  the Stripe page. Amount = plan price in the smallest currency
  unit (×100, except Stripe's zero-decimal currencies). Without a
  configured secret key it shows a clear Arabic page explaining
  how to configure Stripe — never a traceback. A free plan
  (price 0) shows an Arabic "this plan is free" page.
- **Webhook:** `POST /esy_saas_billing/stripe/webhook` (`csrf=False`).
  Verifies the `Stripe-Signature` header with HMAC-SHA256 over
  `timestamp.payload` (plus a 5-minute replay window) using the
  webhook secret from Settings. `checkout.session.completed` /
  `invoice.paid` → subscription `paid` + `active`, client `active`,
  `next_invoice_date` advanced if due. `invoice.payment_failed` →
  `payment_state = failed`. **Always returns HTTP 200** and never
  raises, so Stripe does not retry in a loop. Unknown events and
  unknown subscriptions are logged and ignored.
- **Settings:** a dedicated page (Settings action
  `action_esy_saas_billing_settings`, reachable from the
  subscription form button "إعدادات Stripe"): secret key,
  publishable key, webhook secret, test mode (**ON by default**),
  grace days. Keys live only in `ir.config_parameter`, never in
  code. A "Test connection" button checks the secret key against
  Stripe (`GET /v1/balance`, read-only).

## Views

- Billing group on the subscription form: payment state, last
  invoice, next invoice date, invoice list, buttons (create invoice
  now / pay with Stripe / Stripe settings).
- Stripe settings page (priority 100 — see the comment in the view
  file; a primary settings view at priority 16 would hijack the
  default Settings page, as happened before with `esy_ai_assistant`).

## Assumptions about `esy_saas` (built in parallel)

This module was written against the design spec
(`fixes/saas-layer-DESIGN.md`, Module 2) because `esy_saas` did
not exist in the working copy yet. If the `esy_saas` builder used
different names, adjust these — do **not** guess silently:

1. Subscription form view xmlid is assumed to be
   `esy_saas.view_esy_saas_subscription_form` (the billing tab
   inherits it). If it is named differently, change the
   `inherit_id` in `views/subscription_views.xml`.
2. Field names assumed: `esy.saas.subscription` →
   `client_id`, `plan_id`, `state`, `payment_state`,
   `next_invoice_date`, `invoice_ids` (inverse of
   `esy_saas_subscription_id`); `esy.saas.client` → `name`,
   `contact_email`, `contact_phone`, `state`, `action_suspend()`;
   `esy.saas.plan` → `name`, `price_monthly`, `currency_id`.
3. The Stripe settings are a separate page (own action) rather
   than a section inside the `esy_saas` settings view, because
   that view's xmlid was unknown at build time. It can be merged
   later once the xmlid is known.

## Setup (owner TODOs)

1. Install `esy_saas`, then this module, on the master database.
2. Create a Stripe account, stay in **test mode**.
3. Settings → SaaS Billing Settings: paste `sk_test_` / `pk_test_`
   keys, save, press "اختبار الاتصال بـ Stripe".
4. In the Stripe dashboard add a webhook endpoint pointing to
   `https://<server>/esy_saas_billing/stripe/webhook`, subscribe to
   `checkout.session.completed`, `invoice.paid`,
   `invoice.payment_failed`, and paste the `whsec_...` secret.
5. Only when real payments are wanted: switch off test mode and
   replace the keys with live (`sk_live_` / `pk_live_`) keys.
6. Confirm the crons are active (Settings → Technical → Automation
   → Scheduled Actions).

## Not verified here

- No live Odoo installation and no live Stripe account exist in
  this environment, so installation, the crons, the checkout
  redirect and the webhook were **not** tested live — only
  `py_compile` on all Python files and XML well-formedness on all
  XML files. The first live install must be checked on the test
  server, in Stripe test mode, before any real key is entered.
- The Stripe API call shapes (`checkout/sessions` form fields,
  `v1/balance` check, signature header format) follow Stripe's
  public REST API as documented; they were not verified against a
  live Stripe account here.
