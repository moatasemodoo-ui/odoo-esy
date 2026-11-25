# -*- coding: utf-8 -*-
{
    'name': 'ESY Helpdesk',
    'version': '19.0.1.0.0',
    'category': 'Services/Helpdesk',
    'summary': 'Customer support tickets: stages, priority, assignee and a simple response deadline, linked to customers, sale orders and WhatsApp conversations.',
    'description': """
ESY Helpdesk
============

Own code written for Odoo.Esy on Odoo 19 Community. It imitates the
*idea* of an Enterprise helpdesk (a ticket that moves through stages
until it is resolved) without copying any Enterprise code.

What it provides:
- Ticket: number (HD/ sequence), subject, description, customer,
  assignee, channel (WhatsApp / Email / Phone / Website), priority
  and stage (New / In Progress / Waiting for Customer / Resolved /
  Closed), with chatter and activities.
- Links: a sale order and a Flous Flow WhatsApp conversation, so a
  ticket can be traced back to the order and the chat it came from.
- Simple response SLA: the deadline is computed from the priority
  (Urgent 4h / High 8h / Normal 24h / Low 72h). A ticket is flagged
  overdue when its deadline passes while it is still open, and the
  first-response time is recorded when the agent records a response.
- Kanban / list / form / search views, a Helpdesk app menu, access
  rights for internal users and a multi-company record rule.
""",
    'author': 'Odoo.Esy',
    'website': 'https://odoo.esy',
    'license': 'LGPL-3',
    'depends': ['mail', 'sale', 'crm', 'flousflow_whatsapp'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/esy_helpdesk_ticket_views.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
}
