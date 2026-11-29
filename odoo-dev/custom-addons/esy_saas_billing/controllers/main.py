# -*- coding: utf-8 -*-
"""Stripe Checkout + webhook for SaaS billing.

* Checkout: creates a Stripe Checkout Session (mode=subscription)
  for one subscription. The amount and the currency ALWAYS come
  from the linked ``esy.saas.plan`` record (``price_monthly`` /
  ``currency_id``) — no price is hardcoded anywhere.
* Webhook: verifies the ``Stripe-Signature`` header with
  HMAC-SHA256 and the webhook secret, then applies the event.
  It ALWAYS returns HTTP 200 after processing (and never raises),
  so Stripe does not retry in a loop.

No Stripe key is ever stored in code: keys come from Settings
(``ir.config_parameter``). Without a configured key the checkout
page shows a clear Arabic message instead of a traceback.
Only the ``requests`` library is used (already available in Odoo).
"""
import hashlib
import hmac
import json
import logging

import requests
from odoo import _, fields, http
from odoo.http import request

_logger = logging.getLogger(__name__)

PARAM_SECRET = "esy_saas_billing.stripe_secret"
PARAM_WEBHOOK_SECRET = "esy_saas_billing.stripe_webhook_secret"
PARAM_TEST_MODE = "esy_saas_billing.test_mode"

STRIPE_API = "https://api.stripe.com/v1"

# Currencies Stripe charges without decimal places (no x100).
ZERO_DECIMAL_CURRENCIES = {
    "bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga",
    "pyg", "rwf", "ugx", "vnd", "vuv", "xaf", "xof", "xpf",
}

SIGNATURE_TOLERANCE_SECONDS = 300


def _error_page(title, message):
    """Small Arabic error page (never a traceback)."""
    html = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head><meta charset="utf-8"><title>{title}</title></head>
<body style="font-family: sans-serif; max-width: 640px; margin: 40px auto; line-height: 1.8;">
<h1>{title}</h1>
<p>{message}</p>
<p><a href="/web">العودة إلى النظام</a></p>
</body>
</html>""".format(title=title, message=message)
    return request.make_response(html, headers=[("Content-Type", "text/html; charset=utf-8")])


class EsySaasBillingController(http.Controller):

    # ------------------------------------------------------------------
    # Checkout
    # ------------------------------------------------------------------
    @http.route(
        "/esy_saas_billing/stripe/checkout",
        type="http",
        auth="public",
        methods=["GET", "POST"],
    )
    def stripe_checkout(self, subscription_id=None, **kwargs):
        try:
            return self._stripe_checkout(subscription_id)
        except Exception:
            # Never show a traceback to the visitor.
            _logger.exception("SaaS billing: unexpected error in Stripe checkout.")
            return _error_page(
                _("Payment error"),
                _(
                    "An unexpected error happened while opening the payment page. "
                    "Please try again later or contact the system administrator."
                ),
            )

    def _stripe_checkout(self, subscription_id):
        params = request.env["ir.config_parameter"].sudo()
        secret = (params.get_param(PARAM_SECRET) or "").strip()
        if not secret:
            return _error_page(
                _("Stripe is not configured"),
                _(
                    "Online payment is not set up yet. The administrator needs "
                    "to enter the Stripe keys in Settings (SaaS Billing), "
                    "in test mode first, before payments can be accepted."
                ),
            )
        # Enforce the test-mode flag: a live key in test mode (or a
        # test key in live mode) must never reach Stripe.
        test_mode = str(params.get_param(PARAM_TEST_MODE, True)).lower() not in (
            "false", "0", "")
        if test_mode and not secret.startswith("sk_test_"):
            return _error_page(
                _("Stripe test mode"),
                _(
                    "Stripe test mode is ON, but the secret key is not a "
                    "test key (sk_test_). Fix the key in Settings "
                    "(SaaS Billing) before accepting payments."
                ),
            )
        if not test_mode and not secret.startswith("sk_live_"):
            return _error_page(
                _("Stripe live mode"),
                _(
                    "Stripe test mode is OFF, but the secret key is not a "
                    "live key (sk_live_). Fix the key in Settings "
                    "(SaaS Billing) before accepting payments."
                ),
            )
        try:
            subscription_id = int(subscription_id or 0)
        except (TypeError, ValueError):
            subscription_id = 0
        subscription = (
            request.env["esy.saas.subscription"]
            .sudo()
            .browse(subscription_id)
        )
        if not subscription.exists():
            return _error_page(
                _("Subscription not found"),
                _("The requested subscription does not exist."),
            )
        plan = subscription.plan_id
        if not plan or not plan.price_monthly or plan.price_monthly <= 0:
            return _error_page(
                _("This plan is free"),
                _(
                    "This subscription plan has no price, so there is "
                    "nothing to pay online. Please contact the administrator."
                ),
            )
        currency = (plan.currency_id.name or "").strip().lower()
        if not currency:
            currency = (
                request.env.company.currency_id.name or "sar"
            ).strip().lower()
        if currency in ZERO_DECIMAL_CURRENCIES:
            unit_amount = int(round(plan.price_monthly))
        else:
            unit_amount = int(round(plan.price_monthly * 100))
        base_url = (
            params.get_param("web.base.url") or request.httprequest.host_url
        ).rstrip("/")
        success_url = "%s/web#id=%s&model=esy.saas.subscription&view_type=form" % (
            base_url,
            subscription.id,
        )
        payload = {
            "mode": "subscription",
            "client_reference_id": str(subscription.id),
            "success_url": success_url + "&payment=success",
            "cancel_url": success_url + "&payment=cancelled",
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": currency,
            "line_items[0][price_data][unit_amount]": str(unit_amount),
            "line_items[0][price_data][recurring][interval]": "month",
            "line_items[0][price_data][product_data][name]": plan.name,
            "metadata[subscription_id]": str(subscription.id),
            # Copy the subscription id onto the Stripe subscription AND
            # its invoices: invoice objects carry neither
            # client_reference_id nor the session metadata, so without
            # this the invoice.paid / invoice.payment_failed webhooks
            # can never be matched to a subscription.
            "subscription_data[metadata][subscription_id]": str(subscription.id),
        }
        try:
            response = requests.post(
                "%s/checkout/sessions" % STRIPE_API,
                auth=(secret, ""),
                data=payload,
                timeout=30,
            )
        except requests.RequestException as exc:
            _logger.exception("SaaS billing: could not reach Stripe.")
            return _error_page(
                _("Payment error"),
                _("Could not reach Stripe: %s") % exc,
            )
        if response.status_code != 200:
            _logger.warning(
                "SaaS billing: Stripe checkout failed (HTTP %s): %s",
                response.status_code,
                response.text[:500],
            )
            return _error_page(
                _("Payment error"),
                _(
                    "Stripe refused to open the payment page. "
                    "Please check the Stripe keys in Settings "
                    "(test mode) and try again."
                ),
            )
        session = response.json()
        session_url = session.get("url")
        if not session_url:
            return _error_page(
                _("Payment error"),
                _("Stripe did not return a payment page. Please try again later."),
            )
        return request.redirect(session_url)

    # ------------------------------------------------------------------
    # Webhook
    # ------------------------------------------------------------------
    @http.route(
        "/esy_saas_billing/stripe/webhook",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
    )
    def stripe_webhook(self, **kwargs):
        # Always HTTP 200: Stripe retries on any other status, and a
        # bad event must never cause a retry storm or a traceback.
        try:
            self._stripe_webhook()
        except Exception:
            _logger.exception("SaaS billing: unexpected error in Stripe webhook.")
        return request.make_response("OK")

    def _stripe_webhook(self):
        payload = request.httprequest.get_data() or b""
        params = request.env["ir.config_parameter"].sudo()
        webhook_secret = (params.get_param(PARAM_WEBHOOK_SECRET) or "").strip()
        if not webhook_secret:
            _logger.warning(
                "SaaS billing: webhook received but no webhook secret is "
                "configured; event ignored."
            )
            return
        if not self._verify_signature(payload, webhook_secret):
            _logger.warning(
                "SaaS billing: webhook signature verification failed; event ignored."
            )
            return
        try:
            event = json.loads(payload.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            _logger.warning("SaaS billing: webhook payload is not valid JSON.")
            return
        event_type = event.get("type")
        event_id = event.get("id")
        data_object = (event.get("data") or {}).get("object") or {}
        _logger.info("SaaS billing: webhook event %s received.", event_type)
        # Idempotency: Stripe redelivers an event it thinks was not
        # acknowledged. A redelivery of an already-processed event is
        # skipped instead of applied twice. The record is created only
        # after the event was applied, so a failed processing stays
        # retryable.
        if event_id and self._is_event_processed(event_id):
            _logger.info(
                "SaaS billing: webhook event %s already processed, skipping.",
                event_id)
            return
        if event_type in ("checkout.session.completed", "invoice.paid"):
            self._apply_payment_success(data_object)
        elif event_type == "invoice.payment_failed":
            self._apply_payment_failed(data_object)
        else:
            _logger.info(
                "SaaS billing: webhook event %s ignored (not handled).", event_type
            )
            return
        if event_id:
            self._record_event(event_id, event_type)

    def _is_event_processed(self, event_id):
        return bool(
            request.env["esy.saas.stripe.event"]
            .sudo()
            .search([("event_id", "=", event_id)], limit=1)
        )

    def _record_event(self, event_id, event_type):
        try:
            request.env["esy.saas.stripe.event"].sudo().create({
                "event_id": event_id,
                "event_type": event_type,
            })
        except Exception:
            # A race (two deliveries at once) raises on the UNIQUE
            # constraint; the event was already processed, so ignore.
            _logger.info(
                "SaaS billing: webhook event %s already recorded.", event_id)

    def _verify_signature(self, payload, webhook_secret):
        """Verify the Stripe-Signature header (t=...,v1=...).

        Expected signature: HMAC-SHA256(secret, "<timestamp>.<payload>").
        The timestamp must be recent (replay protection).
        """
        import time

        header = request.httprequest.headers.get("Stripe-Signature") or ""
        timestamp = None
        signatures = []
        for part in header.split(","):
            part = part.strip()
            if part.startswith("t="):
                timestamp = part[2:]
            elif part.startswith("v1="):
                signatures.append(part[3:])
        if not timestamp or not signatures:
            return False
        try:
            event_time = int(timestamp)
        except ValueError:
            return False
        if abs(int(time.time()) - event_time) > SIGNATURE_TOLERANCE_SECONDS:
            _logger.warning("SaaS billing: webhook timestamp too old, rejected.")
            return False
        signed_payload = timestamp.encode("utf-8") + b"." + payload
        expected = hmac.new(
            webhook_secret.encode("utf-8"), signed_payload, hashlib.sha256
        ).hexdigest()
        return any(hmac.compare_digest(expected, sig) for sig in signatures)

    def _find_subscription(self, data_object):
        """Find the subscription an event belongs to.

        Tries, in order:
        1. ``client_reference_id`` (checkout sessions carry it).
        2. ``metadata.subscription_id`` (sessions and invoices whose
           metadata was set through subscription_data carry it).
        3. The invoice's ``subscription`` field — the Stripe
           subscription id — matched against the stored
           ``stripe_subscription_id``.
        4. ``parent.subscription_details`` (newer Stripe API invoice
           shape): its metadata, then its subscription id.
        Invoice objects carry neither client_reference_id nor the
        session metadata, so (3) and (4) are what make invoice.paid /
        invoice.payment_failed matchable at all.
        """
        subscription_id = (
            data_object.get("client_reference_id")
            or (data_object.get("metadata") or {}).get("subscription_id")
        )
        if subscription_id:
            subscription = self._browse_subscription(subscription_id)
            if subscription:
                return subscription
        stripe_sub_id = data_object.get("subscription")
        if stripe_sub_id:
            subscription = self._find_by_stripe_subscription(stripe_sub_id)
            if subscription:
                return subscription
        parent = data_object.get("parent") or {}
        details = parent.get("subscription_details") or {}
        subscription_id = (details.get("metadata") or {}).get("subscription_id")
        if subscription_id:
            subscription = self._browse_subscription(subscription_id)
            if subscription:
                return subscription
        stripe_sub_id = details.get("subscription")
        if stripe_sub_id:
            return self._find_by_stripe_subscription(stripe_sub_id)
        return None

    def _browse_subscription(self, subscription_id):
        try:
            subscription_id = int(subscription_id)
        except (TypeError, ValueError):
            return None
        subscription = (
            request.env["esy.saas.subscription"].sudo().browse(subscription_id)
        )
        return subscription if subscription.exists() else None

    def _find_by_stripe_subscription(self, stripe_subscription_id):
        subscription = (
            request.env["esy.saas.subscription"]
            .sudo()
            .search(
                [("stripe_subscription_id", "=", stripe_subscription_id)],
                limit=1,
            )
        )
        return subscription or None

    def _apply_payment_success(self, data_object):
        from dateutil.relativedelta import relativedelta

        subscription = self._find_subscription(data_object)
        if not subscription:
            _logger.warning(
                "SaaS billing: paid event for unknown subscription (%s).",
                data_object.get("client_reference_id"),
            )
            return
        # Remember the Stripe subscription id from the checkout
        # session, so later invoice events can be matched to it.
        stripe_sub_id = data_object.get("subscription")
        if stripe_sub_id and not subscription.stripe_subscription_id:
            subscription.write({"stripe_subscription_id": stripe_sub_id})
        today = fields.Date.today()
        values = {"payment_state": "paid"}
        # Only a trial or suspended subscription becomes active on
        # payment. A cancelled or expired subscription must NOT be
        # resurrected by a late payment.
        reactivate = subscription.state in ("trial", "suspended")
        if reactivate:
            values["state"] = "active"
            # The pre-suspend state was consumed by this reactivation.
            values["suspended_from_state"] = False
        if not subscription.next_invoice_date or subscription.next_invoice_date <= today:
            values["next_invoice_date"] = today + relativedelta(months=1)
        subscription.write(values)
        if reactivate and subscription.client_id:
            # Reactivate (not just flip the label): a suspended
            # client's users stay deactivated until they are
            # re-activated in the client database.
            try:
                subscription.client_id.action_reactivate()
            except Exception:
                _logger.exception(
                    "SaaS billing: paid, but could not reactivate client %s "
                    "(subscription %s).",
                    subscription.client_id.id, subscription.id)
        _logger.info(
            "SaaS billing: subscription %s marked paid (Stripe).",
            subscription.id,
        )

    def _apply_payment_failed(self, data_object):
        subscription = self._find_subscription(data_object)
        if not subscription:
            _logger.warning(
                "SaaS billing: failed-payment event for unknown subscription (%s).",
                data_object.get("client_reference_id"),
            )
            return
        subscription.write({"payment_state": "failed"})
        _logger.info(
            "SaaS billing: subscription %s marked payment failed (Stripe).",
            subscription.id,
        )
