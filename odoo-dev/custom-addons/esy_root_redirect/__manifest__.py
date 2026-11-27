{
    'name': 'ESY Root Redirect',
    'version': '19.0.1.0.0',
    'summary': 'Redirect the website root URL (/) to the login page (/web/login)',
    'description': (
        'Makes the server address open the Odoo login page directly instead '
        'of the default Odoo website homepage. A temporary (302) redirect, '
        'so it is reversible: uninstall the module to restore the homepage.'
    ),
    'author': 'Odoo.Esy',
    'license': 'LGPL-3',
    'depends': ['website'],
    'data': [],
    'installable': True,
    'application': False,
    'auto_install': False,
}
