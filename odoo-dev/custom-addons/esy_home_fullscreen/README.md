# Esy Full-Screen Apps Page

Makes the Applications list (the `theme_light_dark` HomeMenu grid) open as
one clean full-screen page with **no top bar**, while keeping the app tiles
and the global search (`esy_home_search`).

- The HomeMenu overlay (`.o_tld_home`) already covers the viewport, but the
  top bar (`.o_main_navbar`) was kept on top of it. While the menu is open
  the HomeMenu adds `o_tld_home_open` to `<html>`; this module hides the
  top bar only while that class is present.
- Inner pages never get that class, so they keep the normal top bar.
- Close the Apps page with Escape or by clicking the empty background —
  the top bar returns.
- Works in dark and light mode, Arabic (RTL) and English (LTR). No Odoo
  core change; CSS only.
