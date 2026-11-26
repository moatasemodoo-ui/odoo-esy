# Reopening Odoo.Esy after maintenance mode

The site is in maintenance mode: nginx (`proxy` service) listens on 8069 and
shows the "under development" page to everyone except browsers with the
developer bypass cookie. Odoo itself (`web`) is untouched and still running
internally.

## Reopen (2 commands)

```bash
cd ~/Odoo.Esy
cp docker-compose.yml.bak-20261127-maintenance docker-compose.yml
docker compose up -d
```

This restores the pre-maintenance compose file (Odoo's port 8069 published
directly, no proxy service) and recreates the containers.

## Verify

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8069/web/login
# expect 200
docker compose ps
# web healthy, db healthy, connector running
```

## Notes

- The backup file `docker-compose.yml.bak-20261127-maintenance` is the compose
  file as it was before maintenance mode. If docker-compose.yml was changed
  for other reasons after maintenance mode started, do NOT restore from the
  backup — instead edit docker-compose.yml manually: give `web` back its
  `ports: - "${ODOO_HTTP_PORT:-8069}:8069"` mapping and delete the `proxy`
  service, then `docker compose up -d`.
- After reopening, also sync the working copy / GitHub if the server compose
  file was changed by hand.
- The bypass token file `maintenance-token.txt` and `maintenance/token.conf`
  are server-only and must never be committed to GitHub.
