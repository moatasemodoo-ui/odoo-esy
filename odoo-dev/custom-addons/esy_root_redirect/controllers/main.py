from odoo import http
from odoo.addons.website.controllers.main import Website
from odoo.http import request


class RootRedirect(Website):
    @http.route('/', auth='public', website=True, sitemap=False)
    def index(self, **kw):
        # Temporary redirect (302, not 301) so the change is reversible
        # and browsers do not cache it permanently.
        # The login carries ?redirect=/odoo/index, so after a successful
        # login the user lands on the fixed Applications page
        # (/odoo/index) instead of the default first app: core
        # _get_login_redirect_url() returns the redirect param when
        # present, and /odoo/index is a real route that serves the web
        # client (Home.web_client serves /odoo/<path:subpath>).
        return request.redirect('/web/login?redirect=/odoo/index', code=302)
