# Esy Fixed Applications Page — a REAL, standalone page at /odoo/index

Makes the Applications list a **real, fixed page** of Odoo.Esy at the
stable URL `/odoo/index` — NOT an overlay on top of another page (the
user: «لا تخليها صفحه فوق صفحه اريدها ثابته»).

- It is the page itself: a real client action (`esy_home_apps`, static
  path `index`) whose content IS the Applications list. There is no
  underlying app page beneath it.
- It opens **automatically on a fresh login** (the landing page), via
  `home_controller.js` (an invisible main component). On a refresh /
  deep link to a specific app it does nothing, so it never yanks the
  user out of an app they are working in. After login the user lands
  on `/odoo/index` (see `esy_root_redirect`: `/` →
  `/web/login?redirect=/odoo/index`).
- The **grid (Applications) button always returns to it**: the
  controller intercepts grid-button clicks and navigates to the real
  page instead of opening the old overlay.
- The top of the page shows the five icons the user asked for — the
  company brand (logo + Odooplus name), the clock (attendance), the
  chat (Discuss), the activity (scheduled activities, with its count)
  and the account (user avatar + dropdown with the dark-mode switch,
  preferences and logout) — rendered as the REAL systray components,
  so they behave exactly like the top bar. Their order is the NavBar's
  own order (registry sequence), so in Arabic RTL the strip reads
  left-to-right as [account, brand, activity, chat, clock] — the same
  as the normal top bar. The rest of the top bar (app menus, theme
  switch) stays hidden on this page.
- DESIGN: WordPress admin. The page matches the WordPress-style theme
  (minimalism_theme) already used in this system — same palette
  tokens, same typography, same clean top bar and tile style. The top
  strip is a solid WordPress-style admin bar (surface background +
  bottom border, sticky while the grid scrolls) with a small brand
  (the account avatar is constrained to 28px, the brand name uses the
  theme's brand typography) and all icons the same size, evenly
  spaced and vertically centred. The app-tile labels use the theme's
  typography and a theme-aware ink colour, so the names are clearly
  readable in BOTH dark and light mode.
- The page SCROLLS: the page root is the scroll container and the top
  strip sticks to the top, so when there are more apps than fit on
  screen the grid scrolls down and every app is reachable.
- The app tiles below have a clear **72px gap from the top edge**
  (48px top strip + 24px grid padding), so they are not stuck to the
  top.
- Clicking an app tile opens that app (normal navigation); the grid
  button / `/odoo/index` returns to the fixed page.
- The global search (`esy_home_search`: typing opens the command
  palette) keeps working on this page.

## Launcher redesign + per-user sizes (19.0.1.5.0)

- **Look:** the tiles are real cards — card surface (`--esy-card-bg`),
  light border, subtle shadow — on the Launcher background (light
  `#D9D6E7`, dark `#252A36`, both `--esy-bg-app-launcher`). The app's
  own icon is shown untouched inside the card. Hover lifts the card
  and turns its border Teal; pressing it settles it back; keyboard
  focus shows the Teal ring. The top strip keeps its 48px sticky
  WordPress-style layout and icon order — only its colours moved from
  the dead `--min-*` fallbacks to the `--esy-*` tokens.
- **Sizes, per user:** each user has five settings on their own
  `res.users` record — App Icon Size, App Tile Size, App Name Size,
  App Spacing (Small / Medium / Large) and Apps per Row (Automatic /
  4–8). Medium / Automatic is the default. The Launcher reads them
  through `res.users.esy_get_launcher_settings()` and applies them as
  classes (`.o_esy_size_icon_s/m/l`, `.o_esy_size_tile_*`,
  `.o_esy_size_font_*`, `.o_esy_size_gap_*`, `.o_esy_cols_*`) on the
  page root. Changing one user's settings never affects another user
  (there is no global config parameter for these).
- **Where the settings live:** ONE clear place — My Preferences
  (account menu → My Preferences → Applications Page group). The same
  group also appears in the Users form for admins. Dark / light mode
  is NOT duplicated there: it stays in the account menu, as before.
  A small gear button at the start of the Launcher top strip opens
  My Preferences directly; when it closes, the Launcher re-reads the
  settings so a change applies immediately.

## Per-user Launcher background (19.0.1.6.0)

- **Free colour choice, not presets:** each user has two background
  settings on their own `res.users` record — Launcher Background
  (Light Mode) and Launcher Background (Dark Mode) — in the same
  Applications Page group in My Preferences. Each is a `Char` field
  with Odoo 19's `color` widget: a native colour picker where the
  user picks **any** colour they want (or types any hex value).
  There is deliberately no preset list.
- **One colour per mode:** the Launcher applies the field matching
  the current mode (`<html data-theme-mode>`, watched live, so
  switching dark/light while on the Launcher swaps the colour at
  once). A light-mode colour never leaks into dark mode.
- **Default:** both fields empty means "no choice" — the theme
  default applies (light `#D9D6E7`, dark `#252A36`,
  `--esy-bg-app-launcher`). A user who never sets a colour sees
  exactly the current background.
- **Scope:** the colour applies as an inline background on the page
  root only — the area behind the app tiles. The tiles stay white
  cards with their own icons, and no other page changes.
- **Validation:** only hex colours (`#rgb`, `#rrggbb`, `#rrggbbaa`)
  are accepted — server-side (`@api.constrains` + the getter drops
  invalid values) and in the Launcher JS (same regex). A bad value
  falls back to the default and never reaches a style.

## Surrounding-background toggle + «بطاقة التطبيق» (app card) controls (19.0.1.9.0)

- **The element is the «بطاقة التطبيق» (app card):** the white
  rounded square holding the app icon, with the app name below it.
  All card controls live in the same Applications Page group in My
  Preferences and are labelled with that term, so the user
  recognises them.
- **Card show/hide:** each user has one switch —
  `esy_launcher_tile_bg_enabled` (Boolean, default ON/shown). OFF
  hides ONLY the card's background square (transparent, no border,
  no shadow): the icon and its name appear bare on the page
  background, with no overlap, and the app stays visible and
  clickable. Hover still lifts slightly (no border/shadow); the
  keyboard focus ring is kept. ON restores the white cards. This is
  a show/hide of the CARD BACKGROUND — not of whole apps (hiding
  individual apps is a different feature, not built).
- **Card background colour, separate — or Transparent (شفاف):**
  two free colour pickers — `esy_launcher_tile_bg_light` / `_dark`
  (same `color` widget, any colour, one per mode so the modes never
  confuse each other). Empty = theme card default (light #FFFFFF /
  dark #2A2F3B, `--esy-card-bg`). OR tick the «Transparent App Card
  Background» checkbox (`esy_launcher_tile_bg_transparent`, one
  flag for both modes — transparency is see-through in both): the
  card fill becomes see-through, so the icon and name appear
  directly on the page background, while the card border and shadow
  STAY (that is what makes it different from HIDDEN, which removes
  border and shadow too). Unticking Transparent restores the
  previously chosen colour (the colour fields are kept). Empty
  colour still means the default — never transparent — so
  transparent can never happen by accident. Applied ONLY to the app
  card via the CSS variable `--esy-launcher-tile-bg` on the page
  root (which carries the colour or the literal `transparent`); the
  app icons (`webIconData` images) are never styled, so they keep
  their original colours. Border, shadow, hover lift, press and
  focus ring keep working unchanged.
- **Card size / spacing / font:** the gradual App Card Size slider
  (`esy_launcher_size_pct`, 50–150%, 100% = Medium) drives the
  WHOLE card — its size, the gaps between cards and the app-name
  font size — from the one `--esy-launcher-scale` variable, so they
  stay proportionate; the preset just moves the slider.
- **Surrounding background ON/OFF (separate):** each user has one
  switch — `esy_launcher_bg_enabled` (Boolean, default ON) — plus
  the free colour pickers `esy_launcher_bg_light` / `_dark`. OFF
  means the Launcher root has NO custom background: it is
  transparent, so the area behind the cards shows the plain theme
  surface (light #F7F7FA / dark #252A36, `--esy-bg`), not the
  lavender and not any chosen colour. ON means the chosen colour
  (or the theme default #D9D6E7 / #252A36) applies. Takes effect
  when My Preferences closes (the Launcher re-reads settings, like
  the other settings), and on reload / mode switch.
- **Validation:** same hex-only rule as the page background
  (server `@api.constrains` + getter drops invalid values + same
  regex in JS); a bad card colour falls back to the default card
  colour and never breaks the page.

- **Slider, not only presets:** each user has one App Size setting
  on their own `res.users` record — `esy_launcher_size_pct`, a
  percentage from **50 to 150, 100 = the current Medium size** (the
  default). In My Preferences it is a real slider (widget
  `esy_slider`, a native `<input type="range">` in steps of 5, with
  the value shown as e.g. `115%`). Odoo 19 core has no slider widget,
  so this module defines its own tiny one (`slider_field.js` +
  `slider_field.xml`, modelled on core's `ColorField`).
- **How the size maps:** the Launcher applies the percentage as the
  CSS variable `--esy-launcher-scale` on the page root
  (percentage / 100, e.g. 70% → 0.7, 100% → 1, 130% → 1.3), and the
  icon, tile, app name and gaps all scale from that ONE variable:
  icon 88px × scale (70% → 62px, 150% → 132px), tile column
  130px × scale, label 14px × scale (never below 11px), gaps
  28×16px × scale. Everything stays proportionate at every value.
- **Presets are shortcuts only:** App Size Preset (Small / Medium /
  Large radio) just moves the slider — Small 70, Medium 100, Large
  130. Dragging the slider moves the preset to the nearest value.
  The old four per-dimension size fields are kept in the model and
  kept in sync by onchanges, but no longer shown or used.
- **Validation:** the percentage is constrained to 50–150
  server-side and clamped in the getter and in the Launcher JS, so
  a bad value falls back to 100 (Medium) and never breaks the page.

How it works (proven from Odoo 19 core, no core change):

- `/odoo/index` IS a real route: core `Home.web_client` serves
  `['/web', '/odoo', '/odoo/<path:subpath>', ...]`, so `/odoo/index`
  serves the web client (subpath ignored by the controller).
- The router parses `/odoo/index` as action `index` (router.js
  `urlToState`), and the action service resolves it through this
  component's static `path = "index"` (action_service.js
  `_getActionParams` looks the actions registry up by `path`) —
  exactly like Discuss resolves `/odoo/discuss` through its static
  path `discuss`. So the URL stays `/odoo/index` while on the page.
- The old HomeMenu overlay is killed, not reused: its element
  (`.o_tld_home`) is forced `display: none` by CSS, so it can never
  be seen again, and its "open" class (`o_tld_home_open`) is removed
  whenever this page mounts and whenever an app tile is clicked —
  the orphaned theme's own CSS makes the top bar transparent while
  that class is present, so leaving it on would leave inner app
  pages with a transparent top bar.
- The grid button is intercepted in the capture phase. That is safe
  against the overlay's own capture listener: it calls
  `stopPropagation()`, which does NOT stop other listeners on the
  same node (document) — only `stopImmediatePropagation()` would —
  so our listener still runs and navigates.
- The login landing page is NOT done via a home action in the DB:
  Odoo 19's WebClient (`loadRouterState` → `_loadDefaultApp`) loads
  the first root menu on a fresh login and does not consult
  `res.users.action_id` on startup, so a home action would have no
  effect. Instead the root redirect carries `?redirect=/odoo/index`
  into the login, and the controller opens the action after the web
  client has loaded (its later `doAction` wins over the default-app
  load, which the action service keeps only the last of).
- Works in dark and light mode, Arabic (RTL) and English (LTR).
