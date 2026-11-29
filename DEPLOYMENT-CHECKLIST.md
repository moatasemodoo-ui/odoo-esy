# Odoo.Esy SaaS — Deployment Checklist

A step-by-step checklist for turning a fresh server into the Odoo.Esy SaaS
platform (master database + one database per client). Work through it in
order; tick each item only after you have seen it work.

> **Scope:** this checklist deploys the SaaS *layer* (modules `esy_saas`,
> `esy_saas_billing`, `esy_saas_backup`). It does **not** replace
> `README-INSTALL.md` (first install of Odoo.Esy itself) — do that first,
> then come back here.

## 0. Before you start (owner decisions)

- [ ] Domain bought, e.g. `odoo-esy.com` (the base domain for clients).
- [ ] Wildcard DNS set: `*.odoo-esy.com` → the server IP.
- [ ] Stripe account created (test mode first; live keys only later).
- [ ] Final prices decided (the shipped 149 / 299 / 499 SAR are only
      starting defaults — change them in SaaS → Plans, no code change).
- [ ] A strong master password chosen (and stored safely, not in chat).

## 1. Server config

- [ ] `odoo.conf`: `list_db = True` (database creation is blocked otherwise).
- [ ] `odoo.conf`: `dbfilter = ^%d$` for subdomain routing, **or**
      `dbfilter = ^esy_%d$` if client databases are named `esy_<subdomain>`
      (host `acme.odoo-esy.com` → database `esy_acme`).
- [ ] `odoo.conf`: `db_name = False` (do NOT pin one database).
- [ ] Reverse proxy (nginx) in front of Odoo, `proxy_mode = True`,
      passing the real host so `dbfilter` sees the subdomain.
- [ ] `/web/database/manager` restricted at the reverse proxy / firewall
      (never expose it publicly). Only the SaaS admin may reach it.
- [ ] `ODOO_ADMIN_PASSWD` set in `.env` (strong value, never committed).

## 2. Install the SaaS modules (master database)

- [ ] Copy the three modules to the addons path and `chmod -R a+rX`.
- [ ] Back up the master database (`pg_dump`) before installing.
- [ ] Install: `-i esy_saas,esy_saas_billing,esy_saas_backup`
      (plus `-u` if upgrading an existing install).
- [ ] Restart the web container after the install.
- [ ] Open the master database → the **SaaS** app appears in the menu.

## 3. SaaS settings (SaaS → Settings)

- [ ] Master password = the same value as `ODOO_ADMIN_PASSWD`.
- [ ] Base domain = your domain (e.g. `odoo-esy.com`).
- [ ] Odoo binary / config file paths are correct for your install.
- [ ] Backup directory exists and is writable (default
      `/var/lib/odoo/saas-backups`); keep-count = 7.
- [ ] Stripe: test mode ON, test secret + publishable keys entered.
- [ ] Stripe webhook secret entered (after creating the webhook in the
      Stripe dashboard, see `esy_saas_billing/README.md`).

## 4. Plans (SaaS → Plans)

- [ ] The three default plans are visible (Basic 149, Standard 299,
      Premium 499 SAR, 14 trial days).
- [ ] Prices / trial days / max users / allowed modules adjusted to the
      final decision (edit the records — no code change).
- [ ] Any plan you do not want is deleted from the UI.

## 5. First client (trial run)

- [ ] Create a test client (subdomain `test`, contact email, plan Basic).
- [ ] Press **Provision** → the database `esy_test` is created, the
      plan modules install, and the admin password is shown **once**
      (copy it now — it is never stored).
- [ ] Open `https://test.<your-domain>` → the client login page appears.
- [ ] Log in as the client admin with the one-time password, then change it.
- [ ] Check the client record: state `trial`, database name + URL recorded.

## 6. Billing (test mode)

- [ ] Create a test subscription for the test client (state `active`).
- [ ] Run the invoicing cron once → a DRAFT invoice appears for the plan price.
- [ ] Open the Stripe checkout link → a test checkout session is created.
- [ ] Confirm the webhook marks the subscription `paid` (test event in Stripe).

## 7. Backups

- [ ] Run the backup cron once → a `.zip` appears in the backup directory
      for the test client, and a backup record is created.
- [ ] Confirm retention keeps the last 7 and the newest is never deleted.
- [ ] Restore the test backup into a scratch database once, to prove the
      backup is usable (then drop the scratch database).

## 8. Lifecycle (test)

- [ ] Suspend the test client → its users cannot log in.
- [ ] Reactivate it → users can log in again.
- [ ] Cancel the test client → the database is **kept** (never auto-deleted).
- [ ] Delete the test database only through the confirmation wizard,
      after the client is cancelled.

## 9. Go-live

- [ ] Delete the test client + test database (confirmation wizard).
- [ ] Switch Stripe to live mode and enter the **live** keys.
- [ ] Announce the signup page / subdomain to the first real client.
- [ ] Schedule a weekly check: backup records, failed crons, overdue
      subscriptions, trial expiries.

## Owner still has to do himself

- Buy the domain and set the wildcard DNS.
- Create the Stripe account and switch it to live mode.
- Decide the final prices (edit them in SaaS → Plans).
- Keep the master password safe and rotate it when staff changes.
