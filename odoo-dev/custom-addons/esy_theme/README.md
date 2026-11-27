# Esy Theme — dark/light mode + Design Tokens

**Module:** `esy_theme` · **Version:** 19.0.1.0.0 · **License:** LGPL-3 ·
**Depends:** `web` only · **Application:** no · **Installable:** yes

## What this module is

One owner for the whole Odoo.Esy look:

1. **The dark/light mode, rescued into real files.** Until this module,
   dark mode lived ONLY in stale cached bundles: `theme_light_dark`
   v19.0.3.8.0 was installed in the database but its files existed nowhere
   (not in the repo, not on the server, not anywhere on the filesystem).
   The first bundle regeneration would have deleted dark mode entirely.
   This module re-implements that mode from files that exist, so a bundle
   rebuild can no longer kill it.
2. **The central Design Tokens (`--esy-*`).** One definition of every
   palette colour, light + dark. Other modules consume them in later
   phases; this phase only defines them.

No visual change is intended in this phase: the rescued stylesheet is
behaviour-equivalent to the orphaned one, and the tokens are defined,
not yet consumed by other views.

## The protocol (unchanged — saved preferences survive)

| Piece | Value |
|---|---|
| Storage | `localStorage["odoo_theme_mode"]` — `"light"` or `"dark"`, default `"light"` |
| Attribute | `data-theme-mode` on `<html>` |
| Stylesheet scope | `html[data-theme-mode="dark"]` / `html[data-theme-mode="light"]` |
| Safety net | `MutationObserver` on `<html>` (debounced 200 ms) marks hard-coded white elements with `data-dk-surface` / `data-dk-surface2` / `data-dk-text` / `data-dk-clear`, and purple navbar items with `data-nav-purple`, so the dark stylesheet can recolour them |
| Switch (user-facing) | `esy_dark_mode` in the user menu (`esy_home_search`, sequence 47, "Dark mode" / «الوضع الليلي») — **not** in this module, unchanged |

Files: `static/src/js/esy_theme.js` (protocol + invisible `EsyTheme`
main component, same mount pattern as `EsyGlobalSearch`),
`static/src/css/esy_theme.css` (tokens + rescued stylesheet),
`static/src/xml/esy_theme.xml` (invisible component template).

## Where the rescued rules came from (provenance)

- **CSS (140 rules):** extracted verbatim from the served backend CSS
  bundle `web.assets_backend.min.css`, hash `7dfd7c0` (1,284,453 bytes,
  served 2026-11-27) — the contiguous block introduced by the source
  comment naming `/theme_light_dark/static/src/scss/theme.scss`.
  Verified identical to the served block after stripping whitespace:
  294 `data-theme-mode`, 126 `!important`, 43 `o_tld`, braces balanced
  140/140. Re-printed rule-per-line in Part 2 of `esy_theme.css`; values
  were not hand-edited.
- **JS (behaviour):** re-implemented from the served backend JS bundle
  `web.assets_backend.min.js`, hash `0e7ca78` (7,770,744 bytes), file block
  `/theme_light_dark/static/src/js/theme_switch.js` (3,555 chars: storage
  key, colour parsing, `fixElements`/`fixNavbar` marking, 200 ms debounce,
  `applyMode`, MutationObserver), plus audit §3.1 and `theme_menu.js`.
  Written in Odoo 19 `@odoo-module` form, not copied verbatim as the old
  `odoo.define` code.

## Deliberately NOT rescued

- **The old overlay home** (`home_menu.js` / `HomeMenu` component,
  `.o_tld_home` element, icon tile-stripping). It contains no theme logic;
  the real Applications page is `esy_home_fullscreen` (`/odoo/index`),
  which already hides `.o_tld_home` and removes `o_tld_home_open`.
  The `.o_tld_*` CSS rules are kept in the rescued stylesheet for
  byte-equivalence (they are inert without the component) and may be
  deleted in a later cleanup phase.
- **The top-bar moon button** (`theme_light_dark.switch`, systray
  sequence 1). The user-menu switch `esy_dark_mode` replaces it;
  `home_search.css` hides it.

## Design Tokens (`--esy-*`)

Defined in Part 1 of `esy_theme.css`. Light values under `:root`;
dark values under `html[data-theme-mode="dark"]` (higher specificity,
so they win whenever dark mode is on).

| Token | Light | Dark |
|---|---|---|
| `--esy-bg` (main bg) | `#f7f7fa` | `#252a36` |
| `--esy-bg-app-launcher` | `#d9d6e7` | *(no dark value yet — keeps light until Phase 5 decides)* |
| `--esy-topbar-bg` | `#ffffff` (derived: same as cards) | `#1a1d25` |
| `--esy-sidebar-bg` | `#ffffff` (derived: same as cards) | `#1a1d25` |
| `--esy-card-bg` | `#ffffff` | `#2a2f3b` |
| `--esy-window-bg` | `#ffffff` | `#2a2f3b` (same as cards) |
| `--esy-modal-bg` | `#ffffff` (derived: same as windows) | `#2a2f3b` |
| `--esy-input-bg` | `#ffffff` | `#303542` |
| `--esy-border` | `#e3e3e9` | `#3a3f4b` |
| `--esy-text` | `#34343d` | `#e6e8ed` |
| `--esy-text-secondary` | `#707582` | `#a7adb9` |
| `--esy-teal` | `#398f8a` | `#16b8a6` |
| `--esy-mauve` | `#85466f` | `#85466f` |
| `--esy-focus` | `#398f8a` | `#16b8a6` |
| `--esy-brand-emerald` | `#0e7c66` | `#0e7c66` (hue, mode-independent) |
| `--esy-brand-deep` | `#0a5f4f` | `#0a5f4f` |
| `--esy-brand-bright` | `#2fbf8f` | `#2fbf8f` |
| `--esy-brand-navy` | `#0f2a43` | `#0f2a43` |
| `--esy-brand-gold` | `#e9a426` | `#e9a426` |
| `--esy-brand-soft` | `#d9efe8` | `#2a2f3b` |
| `--esy-brand-ink` | `#16242e` | `#e6e8ed` |
| `--esy-brand-muted` | `#5b6b76` | `#a7adb9` |
| `--esy-brand-bg` | `#f6f8f7` | `#252a36` |
| `--esy-brand-border` | `#dee7e2` | `#3a3f4b` |

## Phase 4 — Core chrome consumes the tokens (v19.0.1.1.0 + v19.0.1.2.0)

Part 3 of `esy_theme.css` converts the generic backend to the tokens,
view by view: (a) top bar / navbar / search panel / control panel /
breadcrumbs / search bar / dropdowns / notifications; (b) list view
(rows, hover, selected row, headers, footer, selection box, required
cells); (c) form view (inputs, focus, labels, required fields via the
Odoo 19 `o_required_modifier` marker, notebook tabs, statusbar arrows,
date/datetime picker); (d) kanban (cards, hover, groups, dashboard);
(e) calendar — full dark design via FullCalendar's own `--fc-*`
variables (verified in core `calendar_renderer.scss`) + explicit dark
day/event rules (audit §5: 0 dark rules before); (f) pivot + graph +
chart text; (g) activity view + Discuss/chatter (audit §5: 0 dark
rules before); (h) modals/dialogs + alerts (functional colour kept as
a 3px inline-start accent border); (i) buttons — Primary Teal,
Secondary Mauve, Danger / Success / Warning (dark ink text on amber)
 / Info keep their functional colours, Disabled muted, Hover / Active /
Focus distinct in both modes.

New tokens added in this phase (both modes): `--esy-teal-hover`,
`--esy-mauve-hover`, `--esy-danger` / `--esy-danger-hover`,
`--esy-success` / `--esy-success-hover`, `--esy-warning`, `--esy-info`,
`--esy-on-warning` (#1a1d25, dark ink text on the amber warning
button), `--esy-focus-ring`, `--esy-hover-bg`, `--esy-selected-bg`
(Teal tint), `--esy-shadow`. Token definitions: 42 → 68.

`!important` policy for Part 3: every Part 3 `!important` is marked
`/* (!)` and exists only to beat an identical rescued `!important` in
Part 2 on the same selector + property (Part 2 carries 126); the only
other uses are marked `/* (!fc)` and beat FullCalendar's own library
rules in the calendar section (Part 2 has no calendar rules). The only
hard-coded hex in Part 3 code is `#ffffff` — white text on the
coloured buttons and Mauve search facets. No behaviour, layout or DOM
change (CSS only); no `direction`/`text-align` rule; logical
properties only (`border-inline-start/end`).

## `!important` policy

The rescued stylesheet carries 126 `!important` declarations, all
inherited verbatim from the orphan. They beat Odoo core rules the dark
mode must override (e.g. the `[data-dk-*]` safety-net recolouring of
hard-coded white backgrounds, `.btn-primary:hover`, the generic dark
`.btn` rule). They are kept in this rescue phase because removing any
of them would be a visual change. Reducing them view-by-view, with a
visual check after each view, is Phase 4 work — not this phase.
New code in this module adds **zero** `!important`.

## RTL / LTR

All new rules use logical values only. The rescued rules contain a
single `text-align: center` (`.o_tld_app`, mirror-neutral) and one
symmetric `left: 0; right: 0` pair (`.o_tld_home`); no `rtl:ignore`
wrapping is needed for either.

## Uninstalling the orphan (procedure, 2026-11-28)

After this module is installed and verified:

1. Full DB backup (`pg_dump`) + file backup (repo tar) first.
2. Uninstall `theme_light_dark` in the database (supported path:
   `ir.module.module.button_immediate_uninstall()` from the Odoo shell;
   it removes the installed record and its 10 `ir_model_data` rows —
   5 `ir.attachment` + 5 `ir.asset`).
3. Force a full bundle regeneration from files only: delete the stale
   `ir_attachment` rows for `web.assets_backend.min.js` /
   `web.assets_backend.min.css` (+ RTL), restart `web`, regenerate from
   the shell with `env['ir.qweb']._get_asset_bundle('web.assets_backend')`
   (Odoo 19 API: `get_version()` / `get_link()`; `AssetsBundle` has no
   `version` property).
4. Prove dark mode survived: the NEW served CSS bundle contains
   `data-theme-mode` rules at the same coverage as before (old count 296)
   and the `--esy-*` tokens; the NEW served JS bundle contains the
   `esy_theme` protocol code and the `esy_dark_mode` switch; NEITHER
   bundle contains any `theme_light_dark` string (0×).

If regeneration fails or dark mode is lost: STOP, report the exact
error, do NOT re-install the orphan.
