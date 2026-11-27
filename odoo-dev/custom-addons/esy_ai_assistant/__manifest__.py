# -*- coding: utf-8 -*-
{
    'name': 'ESY AI Assistant',
    'version': '19.0.1.0.2',
    'category': 'Productivity',
    'summary': 'In-system AI assistant (Google Gemini): answers how-to questions and live company data (sales, stock, customers, invoices) in Arabic.',
    'description': """
ESY AI Assistant
================

Own code written for Odoo.Esy on Odoo 19 Community.

An AI assistant that lives inside Odoo.Esy and answers the user's
questions in Arabic (or English) about:

* How to use the system (built-in help knowledge base: sales orders,
  invoices, stock, customers, WhatsApp inbox, carpentry orders,
  global search, changing the password).
* Live company data: sales summary, top customers, stock levels,
  customer information, invoice summary and low-stock products.

It uses the Google Gemini API (free tier) through its REST API.
The API key and the model name are stored in the system parameters
and can be set from Settings (AI Assistant Settings). A
"Test Connection" button checks the key against Gemini.

Data tools always run as the current user, never with sudo, so Odoo
access rights are respected: a user only gets the data they are
allowed to see. The tools are read-only; the assistant never
creates, modifies or deletes records.
""",
    'author': 'Odoo.Esy',
    'website': 'https://odoo.esy',
    'license': 'LGPL-3',
    'depends': ['base', 'web', 'sale', 'stock', 'account'],
    'data': [
        'views/res_config_settings_views.xml',
        'views/menu_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'esy_ai_assistant/static/src/css/ai_assistant.css',
            'esy_ai_assistant/static/src/xml/ai_assistant.xml',
            'esy_ai_assistant/static/src/js/ai_assistant.js',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}
