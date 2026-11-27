# ESY Root Redirect — redirect the website root URL (/) to the login page.
# The website module's built-in redirect records (website.rewrite) cannot do
# this: 301/302 rewrites are only evaluated as a fallback when NO route
# matches, and '/' always matches Website.index; a 308 rewrite to
# /web/login is rejected because /web/login is an existing route.
# So this module overrides Website.index (Odoo's leaf-class controller
# resolution binds the most-derived implementation to '/').
from . import controllers
