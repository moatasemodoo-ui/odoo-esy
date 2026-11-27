#!/usr/bin/env bash
# Odoo.Esy — first install of the core modules, with a safe ZATCA fallback.
#   ./tools/install-modules.sh [db-name]
#   db-name defaults to ODOO_DB_NAME from .env (or "odoo-esy").
# Behaviour:
#   1. Checks, INSIDE the web container, whether l10n_sa_edi exists in the
#      official Odoo image (the dependency of flousflow_zatca).
#   2. If it exists: installs all 10 modules, including flousflow_zatca.
#   3. If it does NOT exist: installs the other 9, writes a clear warning
#      to zatca-skipped.log, and exits 0 — the rest of the system is usable
#      and no electronic invoice may be issued until ZATCA is resolved.
#      (Previously the single -i list failed as a whole on this one module.)
# Run this only after: ./tools/preflight.sh && docker compose up -d db
set -euo pipefail

cd "$(dirname "$0")/.."

DB="${1:-}"
if [ -z "$DB" ]; then
  if [ -f .env ]; then
    # shellcheck disable=SC1091
    set -a; . ./.env; set +a
  fi
  DB="${ODOO_DB_NAME:-odoo-esy}"
fi

BASE_MODULES="odoo_esy_brand,odoo_auto_direction,flousflow_accounting,flousflow_whatsapp,flousflow_whatsapp_meta,mohammed_hr,esy_sale_contract,warehouse_physical_count,sale_return_manager"

echo "== Odoo.Esy module install — database: $DB =="

if ! docker compose ps db --format json 2>/dev/null | grep -q .; then
  echo "[FAIL] db service is not up. Run: docker compose up -d db"
  exit 1
fi

echo "-- Checking for l10n_sa_edi inside the web image..."
if docker compose run --rm web test -d /usr/lib/python3/dist-packages/odoo/addons/l10n_sa_edi 2>/dev/null; then
  echo "[ OK ] l10n_sa_edi exists — installing all 10 modules (including flousflow_zatca)"
  MODULES="$BASE_MODULES,flousflow_zatca"
else
  echo "[WARN] l10n_sa_edi NOT in odoo image — installing 9 modules, SKIPPING flousflow_zatca"
  echo "       Do NOT issue ZATCA e-invoices until this is resolved (see README-INSTALL.md §3)."
  {
    echo "date: $(date -u +%FT%TZ)"
    echo "database: $DB"
    echo "reason: l10n_sa_edi missing from the odoo image"
    echo "installed: $BASE_MODULES"
    echo "skipped: flousflow_zatca"
  } > zatca-skipped.log
  MODULES="$BASE_MODULES"
fi

echo "-- Installing: $MODULES"
docker compose run --rm web odoo -c /etc/odoo/odoo.conf \
  -d "$DB" -i "$MODULES" --stop-after-init

echo "== Done. Next: docker compose up -d =="
if [ -f zatca-skipped.log ]; then
  echo "NOTE: flousflow_zatca was skipped — see zatca-skipped.log"
fi
