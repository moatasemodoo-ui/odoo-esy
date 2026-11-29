# ESY SaaS — SaaS Core (Odoo 19)

Master database runs this module. Every client gets their **own separate
Odoo database** (one DB per client). Multi-company is for branches inside
ONE client, NOT multi-tenancy.

## Plans are data, not code

The owner defines the plans from the UI (**SaaS → Plans**). A plan record
holds the name, monthly price, currency, trial days, max users, storage
limit and allowed modules — all editable at any time, with no code change.

- The three plans shipped in `data/plan_data.xml` (Basic 149 SAR, Standard
  299 SAR, Premium 499 SAR, 14 trial days) are **only initial default
  values**. The owner can edit any of them, add a new plan, or delete a
  plan from the UI.
- No price, trial days, max users or module list is hardcoded in any
  Python file. Provisioning, trial dates and plan enforcement always read
  the values from the `esy.saas.plan` record.
- The plan data file uses `noupdate="1"`, so a module upgrade never
  overwrites a plan the owner edited and never brings back a plan the
  owner deleted.
- When a plan has no allowed modules, provisioning installs no extra
  modules (the client database still works with the Odoo core) and logs
  that the admin should add modules to the plan and provision again.

## Provisioning flow (idempotent)

`SaaS → Clients → Provision` (SaaS Manager only):

1. Fails with a clear error when the master password is not set in
   SaaS → Settings.
2. Creates the database `esy_<subdomain>` with
   `odoo.service.db.exp_create_database` (language `ar_001`, admin login
   = contact email). When the database already exists, creation is
   skipped and the log says so — running Provision twice is safe.
3. Installs the modules allowed by the plan with the Odoo CLI
   (`odoo -c <conf> -d <db> -i <modules> --stop-after-init`).
4. Configures the new database through the registry pattern (company
   name = client name, admin language `ar_001`).
5. Shows the generated admin password **once** in a popup. It is never
   stored anywhere.

## Lifecycle

- **Suspend / Reactivate**: sets the client state and toggles `active`
  on all non-admin users in the client database (admin user id 2 is
  always excluded).
- **Cancel**: cancels the client and its subscriptions. It **never**
  deletes the database.
- **Delete Database**: a separate confirmation wizard, only for a
  cancelled client. There is no automatic deletion anywhere.

## Crons (daily)

- `SaaS: Expire Trials` — subscriptions in trial whose end date passed
  become `expired`, and so does the client.
- `SaaS: Enforce Plans` — compares active users (admin excluded) with
  the plan max users, and installed modules with the plan allowed
  modules. Violations are written on the client record; a violation
  **never** suspends a client automatically — the SaaS manager decides.

## Settings (SaaS → Settings)

- Master password (`esy_saas.master_password`): must be the same value as
  the server `admin_passwd` (ODOO_ADMIN_PASSWD). Never hardcoded.
- Base domain (`esy_saas.base_domain`, default `odoo-esy.com`): client
  addresses are `https://<subdomain>.<base domain>`.
- Odoo binary / config file: used by the module-install CLI step.
- Backup directory and grace days are configured in their own
  modules' settings (see `esy_saas_backup` and `esy_saas_billing`).

## Stripe (billing) and backups

- **Stripe**: see `esy_saas_billing/README.md` — test mode by default,
  keys in SaaS → Settings (Stripe section), checkout + webhook, then
  switch to live keys when ready. No key is ever stored in code.
- **Backups**: see `esy_saas_backup/README.md` — daily automatic
  per-client backup, last 7 kept, files stay on the server.

## Deployment notes

- The server config needs `list_db=True` (database creation is blocked
  otherwise) and `dbfilter = ^%d$` for subdomain routing, e.g. host
  `acme.odoo-esy.com` → database `esy_acme` requires
  `dbfilter = ^esy_%d$`.
- Wildcard DNS (`*.odoo-esy.com`) + a reverse proxy in front of Odoo.
- The `account.move` link field `esy_saas_subscription_id` is defined
  here so `subscription.invoice_ids` works even before the billing
  module is installed; `esy_saas_billing` reuses it.
- The plan data file references modules by their external IDs
  (`sale.module_sale`, `flousflow_whatsapp.module_flousflow_whatsapp`,
  …). All of them exist in this repo's `custom-addons`. If esy_saas is
  ever installed somewhere without one of the custom modules, remove
  that ref from `data/plan_data.xml` first.

## Security

- Groups: **SaaS Manager** (full access, provisioning, lifecycle,
  database deletion) and **SaaS User** (read everything, edit clients
  and subscriptions, cannot create/delete them, cannot provision).
- No secrets in code. The generated admin password is shown once and
  never stored. The master password lives only in `ir.config_parameter`.

## Not live-tested

This module was written and syntax-checked without a live Odoo server.
Install it on the test server with `-i esy_saas`, then verify: the three
plans appear, a test client provisions, the password popup shows once,
suspend/reactivate toggles the users in the client database, and the two
crons exist and run.
