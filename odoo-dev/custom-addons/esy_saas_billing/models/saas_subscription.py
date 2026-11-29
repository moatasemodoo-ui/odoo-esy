# -*- coding: utf-8 -*-
"""SaaS billing on ``esy.saas.subscription``.

Rules (from the design spec, plus the owner's clarification):

* NO plan value is ever hardcoded here: the price, the currency and
  the period always come from the linked ``esy.saas.plan`` record
  (``price_monthly``, ``currency_id``). The owner edits plans from
  the UI (SaaS -> Plans) and billing follows the record.
* Invoices are created as DRAFT ``account.move`` (``out_invoice``)
  in the master database, so the admin can review them before
  posting. Nothing is posted automatically.
* Grace days come from Settings (``esy_saas_billing.grace_days``),
  never from a literal in the invoicing logic.
"""
import logging

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

PARAM_GRACE_DAYS = "esy_saas_billing.grace_days"
DEFAULT_GRACE_DAYS = 7


class SaasSubscription(models.Model):
    _inherit = "esy.saas.subscription"

    last_invoice_id = fields.Many2one(
        "account.move",
        string="Last Invoice",
        compute="_compute_last_invoice_id",
        store=True,
        help="Most recent invoice generated for this subscription.",
    )
    stripe_subscription_id = fields.Char(
        string="Stripe Subscription ID",
        readonly=True, copy=False,
        help="Stripe subscription id (sub_...) created by the first "
             "Checkout session. Webhook invoice events carry only this "
             "id, so it is how invoice.paid / invoice.payment_failed "
             "are matched back to this subscription.",
    )

    def _require_manager(self):
        # Same gate as esy.saas.client: has_group() has no superuser
        # bypass in Odoo 19, so crons (user_root) and sudo() calls
        # pass through env.su instead.
        if self.env.su:
            return
        if not self.env.user.has_group('esy_saas.group_saas_manager'):
            raise AccessError(_(
                'Only a SaaS Manager can do this. Ask a SaaS Manager.'
            ))

    @api.depends("invoice_ids", "invoice_ids.invoice_date")
    def _compute_last_invoice_id(self):
        for subscription in self:
            invoices = subscription.invoice_ids.sorted(
                key=lambda move: (move.invoice_date or fields.Date.today(), move.id),
                reverse=True,
            )
            subscription.last_invoice_id = invoices[:1]

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _get_grace_days(self):
        """Grace days from Settings (default 7, changeable by the owner)."""
        try:
            return int(
                self.env["ir.config_parameter"]
                .sudo()
                .get_param(PARAM_GRACE_DAYS, DEFAULT_GRACE_DAYS)
            )
        except (TypeError, ValueError):
            return DEFAULT_GRACE_DAYS

    def _get_income_account(self, journal):
        """Income account for a SaaS invoice line.

        Prefers the sale journal's default account, then any income
        account of the current company. Raises a clear Arabic error
        if none exists, instead of creating a broken invoice.
        """
        if journal and journal.default_account_id:
            return journal.default_account_id
        account = self.env["account.account"].search(
            [
                ("account_type", "=", "income"),
                ("company_id", "=", self.env.company.id),
            ],
            limit=1,
        )
        if not account:
            raise UserError(
                _(
                    "No income account is configured for the company. "
                    "Please set a default account on the sales journal "
                    "or create an income account first."
                )
            )
        return account

    # ------------------------------------------------------------------
    # Invoice generation (cron + manual button)
    # ------------------------------------------------------------------
    def action_create_invoice(self):
        """Create one DRAFT monthly invoice for each subscription.

        One line: the plan name + the billing month, quantity 1,
        unit price = the plan's ``price_monthly`` (read from the
        plan record, never hardcoded). Due date = today + grace days.
        ``next_invoice_date`` moves one month forward from the later
        of the old value and today, so a missed month never triggers
        an immediate second invoice.
        Only active/trial subscriptions can be invoiced (a cancelled
        or expired subscription never gets a new invoice), and a
        missing sale journal fails with a clear error instead of an
        invoice with no journal (account.move.journal_id is
        required=True in Odoo 19). Returns the created invoices.
        """
        self._require_manager()
        today = fields.Date.today()
        created = self.env["account.move"]
        for subscription in self:
            if subscription.state not in ("active", "trial"):
                raise UserError(_(
                    "Cannot create an invoice for subscription %s: it is %s."
                ) % (subscription.id, subscription.state))
            plan = subscription.plan_id
            if not plan:
                _logger.warning(
                    "SaaS billing: subscription %s has no plan, skipping invoice.",
                    subscription.id,
                )
                continue
            partner = subscription.client_id._get_or_create_partner()
            journal = self.env["account.journal"].search(
                [("type", "=", "sale"), ("company_id", "=", self.env.company.id)],
                limit=1,
            )
            if not journal:
                raise UserError(_(
                    "No sale journal exists for the company. Create one "
                    "(Accounting -> Configuration -> Journals) before "
                    "invoicing subscription %s."
                ) % subscription.id)
            account = subscription._get_income_account(journal)
            period = today.strftime("%Y-%m")
            line_name = _("%(plan)s — monthly subscription (%(period)s)") % {
                "plan": plan.name,
                "period": period,
            }
            invoice_vals = {
                "move_type": "out_invoice",
                "partner_id": partner.id,
                "journal_id": journal.id,
                "invoice_date": today,
                "invoice_date_due": today
                + relativedelta(days=subscription._get_grace_days()),
                "invoice_origin": plan.name,
                "esy_saas_subscription_id": subscription.id,
                "invoice_line_ids": [
                    (
                        0,
                        0,
                        {
                            "name": line_name,
                            "quantity": 1,
                            "price_unit": plan.price_monthly,
                            "account_id": account.id,
                        },
                    )
                ],
            }
            # Only pass a currency when the plan has one: passing
            # currency_id=False explicitly would bypass Odoo's default
            # instead of letting it compute the company currency.
            if plan.currency_id:
                invoice_vals["currency_id"] = plan.currency_id.id
            invoice = self.env["account.move"].create(invoice_vals)
            base_date = subscription.next_invoice_date or today
            if base_date < today:
                base_date = today
            subscription.write(
                {
                    "payment_state": "unpaid",
                    "next_invoice_date": base_date + relativedelta(months=1),
                }
            )
            _logger.info(
                "SaaS billing: created draft invoice %s for subscription %s "
                "(plan %s, amount %s).",
                invoice.name or invoice.id,
                subscription.id,
                plan.name,
                plan.price_monthly,
            )
            created |= invoice
        return created

    def action_open_stripe_checkout(self):
        """Open the Stripe Checkout page for this subscription."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": "/esy_saas_billing/stripe/checkout?subscription_id=%s"
            % self.id,
            "target": "new",
        }

    # ------------------------------------------------------------------
    # Crons (called from data/cron.xml)
    # ------------------------------------------------------------------
    @api.model
    def _cron_create_invoices(self):
        """Daily: invoice active subscriptions whose date has come.

        A subscription whose ``next_invoice_date`` is empty is due as
        well: new active subscriptions start with no date, and
        nothing else ever sets it, so excluding them would mean the
        first invoice is never created automatically.
        """
        today = fields.Date.today()
        subscriptions = self.search(
            [
                ("state", "=", "active"),
                "|",
                ("next_invoice_date", "=", False),
                ("next_invoice_date", "<=", today),
            ]
        )
        _logger.info(
            "SaaS billing: monthly invoicing cron found %s subscription(s).",
            len(subscriptions),
        )
        for subscription in subscriptions:
            try:
                subscription.action_create_invoice()
            except Exception:
                # One bad subscription must not stop the whole cron.
                _logger.exception(
                    "SaaS billing: failed to create invoice for subscription %s.",
                    subscription.id,
                )
        return True

    @api.model
    def _cron_check_overdue(self):
        """Daily: mark overdue subscriptions, suspend after grace days.

        Only POSTED invoices count as overdue: a DRAFT invoice is not
        a debt yet (the admin has not posted it), so it must never
        mark a subscription overdue or suspend a client. When no
        overdue invoice remains, a stale 'overdue' flag is cleared
        (paid in full -> 'paid', otherwise -> 'unpaid'), so a payment
        made outside Stripe is reflected too.
        """
        today = fields.Date.today()
        grace_days = self._get_grace_days()
        subscriptions = self.search(
            [("state", "in", ["active", "trial"])]
        )
        for subscription in subscriptions:
            overdue_moves = subscription.invoice_ids.filtered(
                lambda move: move.state == "posted"
                and move.payment_state in ("not_paid", "partial")
                and move.invoice_date_due
                and move.invoice_date_due < today
            )
            if not overdue_moves:
                if subscription.payment_state == "overdue":
                    posted = subscription.invoice_ids.filtered(
                        lambda move: move.state == "posted")
                    if posted and all(
                            move.payment_state == "paid"
                            for move in posted):
                        subscription.payment_state = "paid"
                    else:
                        subscription.payment_state = "unpaid"
                continue
            oldest_due = min(overdue_moves.mapped("invoice_date_due"))
            days_overdue = (today - oldest_due).days
            subscription.payment_state = "overdue"
            _logger.info(
                "SaaS billing: subscription %s overdue by %s day(s).",
                subscription.id,
                days_overdue,
            )
            if days_overdue > grace_days and subscription.state == "active":
                client = subscription.client_id
                try:
                    client.action_suspend()
                except Exception:
                    _logger.exception(
                        "SaaS billing: failed to suspend client %s for "
                        "overdue subscription %s.",
                        client.id,
                        subscription.id,
                    )
                    continue
                _logger.info(
                    "SaaS billing: suspended client %s (subscription %s "
                    "overdue by %s days, grace is %s).",
                    client.id,
                    subscription.id,
                    days_overdue,
                    grace_days,
                )
        return True
