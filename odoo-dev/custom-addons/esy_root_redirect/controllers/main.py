from odoo import http
from odoo.addons.website.controllers.main import Website
from odoo.http import request


class RootRedirect(Website):
    @http.route('/', auth='public', website=True, sitemap=False)
    def index(self, **kw):
        # Temporary redirect (302, not 301) so the change is reversible
        # and browsers do not cache it permanently.
        return request.redirect('/web/login', code=302)
