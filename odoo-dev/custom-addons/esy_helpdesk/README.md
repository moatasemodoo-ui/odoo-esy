# ESY Helpdesk

Own code for Odoo.Esy on Odoo 19 Community. It imitates the *idea* of an
Enterprise helpdesk — a support ticket that moves through stages until it
is resolved — without copying any Enterprise code. Odoo 19 Community has
no helpdesk model, so `esy.helpdesk.ticket` is new.

## What it does

- Ticket with number (`HD/YYYY/0001`), subject, description, customer,
  assignee, channel (WhatsApp / Email / Phone / Website), priority
  (Low / Normal / High / Urgent) and stage (New / In Progress /
  Waiting for Customer / Resolved / Closed).
- Links to a sale order and to a Flous Flow WhatsApp conversation.
- Simple response target: the deadline is computed from the priority
  (Urgent 4h, High 8h, Normal 24h, Low 72h). Overdue tickets are
  flagged in red in the list. "Record First Response" stamps the time
  and the response time in hours.
- Kanban / list / form / search views, chatter, multi-company rule.

## Install

```
docker compose exec web odoo -c /etc/odoo/odoo.conf -d odoo-esy \
  -i esy_helpdesk --stop-after-init \
  --db_host=db --db_user=odoo --db_password="$PW"
docker compose restart web
```

## Limits (honest)

- The SLA is a first-response target only: no escalation rules, no
  working-hours calendar, no per-team policies (those are the bigger
  Enterprise features, for a later round).
- The "Overdue" flag is stored, so it refreshes when a ticket is
  written (stage change, response, edit) — not by the clock alone.
  A daily cron to refresh it is a small later addition.
- There is no customer portal for tickets yet; tickets are created by
  staff from the backend.
