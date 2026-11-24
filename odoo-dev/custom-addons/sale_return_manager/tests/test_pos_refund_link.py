# -*- coding: utf-8 -*-
"""Tests for the POS refund-order link (refund_pos_order_id) on sale.return.

Written 2026-11-24. NOT RUN: there is no Odoo/Docker runtime in this
environment, so these tests were written from the module code and the
standard POS fixture pattern only (pos.config -> pos.session ->
pos.order, paid with a cash payment method) and have never executed.
Run them after upgrading the module, e.g.:

    odoo-bin -c <config> -d <db> -i sale_return_manager \
        --test-enable --stop-after-init -u sale_return_manager
"""
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestPosRefundLink(TransactionCase):
    def setUp(self):
        super().setUp()
        self.partner = self.env["res.partner"].create({"name": "POS Customer"})
        self.other_partner = self.env["res.partner"].create({"name": "Other Customer"})
        self.product = self.env["product.product"].create({
            "name": "POS Product", "type": "consu",
            "list_price": 100.0, "sale_ok": True,
        })
        sale_journal = self.env["account.journal"].search(
            [("type", "=", "sale"), ("company_id", "=", self.env.company.id)], limit=1)
        cash_journal = self.env["account.journal"].search(
            [("type", "=", "cash"), ("company_id", "=", self.env.company.id)], limit=1)
        self.config = self.env["pos.config"].create({
            "name": "Test POS",
            "journal_id": sale_journal.id,
            "invoice_journal_id": sale_journal.id,
        })
        self.payment_method = self.env["pos.payment.method"].create({
            "name": "Cash",
            "is_cash_count": True,
            "journal_id": cash_journal.id,
        })
        self.config.payment_method_ids = [(6, 0, self.payment_method.ids)]
        self.session = self.env["pos.session"].create({
            "config_id": self.config.id,
            "user_id": self.env.user.id,
        })
        self.original_order = self._create_pos_order(self.partner, qty=2)
        self.refund_order = self._create_pos_order(self.partner, qty=-2)
        self._pay(self.original_order)
        self._pay(self.refund_order)

    def _create_pos_order(self, partner, qty):
        return self.env["pos.order"].create({
            "session_id": self.session.id,
            "partner_id": partner.id,
            "lines": [(0, 0, {
                "product_id": self.product.id,
                "qty": qty,
                "price_unit": 100.0,
            })],
        })

    def _pay(self, order):
        order.add_payment({
            "payment_method_id": self.payment_method.id,
            "amount": order.amount_total,
        })
        order.action_pos_order_paid()

    def _create_return(self, **kwargs):
        vals = {
            "partner_id": self.partner.id,
            "pos_order_id": self.original_order.id,
            "refund_pos_order_id": self.refund_order.id,
            "line_ids": [(0, 0, {
                "product_id": self.product.id,
                "pos_order_line_id": self.original_order.lines[0].id,
                "return_qty": 2.0,
                "return_type": "good",
            })],
        }
        vals.update(kwargs)
        return self.env["sale.return"].create(vals)

    def test_refund_link_stored_and_source_is_pos(self):
        ret = self._create_return()
        self.assertEqual(ret.refund_pos_order_id, self.refund_order)
        self.assertEqual(ret.pos_order_id, self.original_order)
        self.assertEqual(ret.source_type, "pos")

    def test_refund_link_requires_original_order(self):
        with self.assertRaises(ValidationError):
            self.env["sale.return"].create({
                "partner_id": self.partner.id,
                "refund_pos_order_id": self.refund_order.id,
            })

    def test_refund_order_must_differ_from_original(self):
        with self.assertRaises(ValidationError):
            self._create_return(refund_pos_order_id=self.original_order.id)

    def test_non_refund_order_rejected(self):
        other_sale = self._create_pos_order(self.partner, qty=1)
        with self.assertRaises(ValidationError):
            self._create_return(refund_pos_order_id=other_sale.id)

    def test_refund_order_partner_must_match(self):
        other_refund = self._create_pos_order(self.other_partner, qty=-1)
        with self.assertRaises(ValidationError):
            self._create_return(refund_pos_order_id=other_refund.id)

    def test_process_with_refund_link_is_tracking_only(self):
        ret = self._create_return()
        ret.action_process()
        self.assertEqual(ret.state, "done")
        self.assertFalse(ret.credit_note_ids)
        self.assertFalse(ret.picking_ids)

    def test_process_requires_paid_refund_order(self):
        unpaid_refund = self._create_pos_order(self.partner, qty=-2)
        ret = self._create_return(refund_pos_order_id=unpaid_refund.id)
        with self.assertRaises(UserError):
            ret.action_process()
