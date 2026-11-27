# Esy Full-Screen Apps Page — Fixed Home Page

Makes the Applications list (the `theme_light_dark` HomeMenu grid) the
**fixed home page** of Odoo.Esy:

- It opens **automatically on a fresh login** (the landing page), via
  `home_opener.js` (an invisible main component). On a refresh / deep
  link to a specific app it does nothing, so it never yanks the user
  out of an app they are working in.
- The **grid (Applications) button always returns to it** — that is
  the HomeMenu toggle itself, unchanged.
- It shows as one clean full-screen page with **no top bar**, while
  keeping the app tiles and the global search (`esy_home_search`).
- The icons have a clear **72px gap from the top edge** of the page
  (they are not stuck to the top now that the top bar is hidden).

How it works (proven, no Odoo core change):

- The HomeMenu overlay (`.o_tld_home`) already covers the viewport, but
  the top bar (`.o_main_navbar`) was kept on top of it. While the menu
  is open the HomeMenu adds `o_tld_home_open` to `<html>`; the CSS
  hides the top bar only while that class is present.
- Inner pages never get that class, so they keep the normal top bar.
- Close the Apps page with Escape or by clicking the empty background —
  the top bar returns.
- Clicking an app tile opens that app (normal navigation); the Apps
  home page stays the fixed home the grid button returns to.
- The login landing page is done by clicking the grid button (the
  public DOM interface the user clicks), NOT by importing
  `homeMenuState` from the orphaned `theme_light_dark` and NOT by
  setting a home action in the DB: Odoo 19's WebClient
  (`loadRouterState` → `_loadDefaultApp`) loads the first root menu
  on a fresh login and does not consult `res.users.action_id` on
  startup, and there is no `ir.actions` record that opens the
  HomeMenu overlay (it is a `main_components` overlay, not an
  action), so a home action would have no effect on the landing
  page. If the HomeMenu code ever vanishes, the click is a no-op
  and nothing breaks.
- Works in dark and light mode, Arabic (RTL) and English (LTR).
