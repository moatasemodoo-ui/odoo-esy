# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase


class TestEsyHelpdeskTicket(TransactionCase):
    def setUp(self):
        super().setUp()
        self.partner = self.env['res.partner'].create({
            'name': 'Helpdesk Customer', 'customer_rank': 1,
        })

    def _create_ticket(self, **kwargs):
        vals = {'subject': 'Internet is down', 'partner_id': self.partner.id}
        vals.update(kwargs)
        return self.env['esy.helpdesk.ticket'].create(vals)

    def test_number_uses_sequence_and_defaults(self):
        ticket = self._create_ticket()
        self.assertTrue(ticket.name.startswith('HD/'))
        self.assertEqual(ticket.stage, 'new')
        self.assertEqual(ticket.priority, '1')
        self.assertEqual(ticket.channel, 'whatsapp')

    def test_deadline_depends_on_priority(self):
        urgent = self._create_ticket(priority='3')
        low = self._create_ticket(priority='0')
        self.assertLess(urgent.response_deadline, low.response_deadline)
        self.assertEqual(
            (urgent.response_deadline - urgent.create_date).total_seconds(),
            4 * 3600)

    def test_stage_flow_and_close_guard(self):
        ticket = self._create_ticket()
        ticket.action_start()
        self.assertEqual(ticket.stage, 'in_progress')
        with self.assertRaises(UserError):
            ticket.action_close()
        ticket.action_resolve()
        ticket.action_close()
        self.assertEqual(ticket.stage, 'closed')
        ticket.action_reopen()
        self.assertEqual(ticket.stage, 'in_progress')

    def test_first_response_stamps_time(self):
        ticket = self._create_ticket()
        self.assertFalse(ticket.first_response_at)
        ticket.action_record_first_response()
        self.assertTrue(ticket.first_response_at)
        self.assertEqual(ticket.stage, 'in_progress')
        self.assertGreaterEqual(ticket.response_time_hours, 0.0)
