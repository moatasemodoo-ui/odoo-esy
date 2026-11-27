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
