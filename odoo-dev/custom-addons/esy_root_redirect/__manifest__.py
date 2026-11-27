{
    'name': 'ESY Root Redirect',
    'version': '19.0.1.1.0',
    'summary': 'Redirect the website root URL (/) to the login page, and after login to the fixed Applications page (/odoo/index)',
    'description': (
        'Makes the server address open the Odoo login page directly instead '
        'of the default Odoo website homepage, and after a successful login '
        'the user lands on the fixed Applications page (/odoo/index). '
        'A temporary (302) redirect, so it is reversible: uninstall the '
        'module to restore the homepage.'
    ),
    'author': 'Odoo.Esy',
    'license': 'LGPL-3',
    'depends': ['website'],
    'data': [],
    'installable': True,
    'application': False,
    'auto_install': False,
}
