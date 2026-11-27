#!/usr/bin/env bash
# Odoo.Esy — preflight check. Run BEFORE the first `docker compose up`.
#   ./tools/preflight.sh
# Exits non-zero on any FAIL. WARNs do not block, but read them.
# This script never prints secret values, only variable names.
set -uo pipefail

FAIL=0
WARN=0
fail() { echo "  [FAIL] $1"; FAIL=$((FAIL+1)); }
warn() { echo "  [WARN] $1"; WARN=$((WARN+1)); }
ok()   { echo "  [ OK ] $1"; }

echo "== Odoo.Esy preflight =="

# 1. Run from the repo root
if [ ! -f docker-compose.yml ] || [ ! -f odoo.conf ] || [ ! -f .env.example ]; then
  fail "run this from the repo root (docker-compose.yml / odoo.conf not found here)"
  exit 1
fi
ok "repo root found"

# 2. .env exists and is not committed
if [ ! -f .env ]; then
  fail ".env missing — run: cp .env.example .env  (then fill in real secrets)"
else
  ok ".env exists"
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    if git ls-files --error-unmatch .env >/dev/null 2>&1; then
      fail ".env is tracked by git — remove it from the index NOW (git rm --cached .env)"
    else
      ok ".env is not tracked by git"
    fi
  fi
  # No placeholder values left
  if grep -q "CHANGE_ME" .env; then
    fail ".env still contains CHANGE_ME — fill in every secret (openssl rand -hex 32)"
  else
    ok "no CHANGE_ME placeholders in .env"
  fi
  # Required variables present and non-empty (values are never printed)
  for var in POSTGRES_USER POSTGRES_PASSWORD ODOO_ADMIN_PASSWD FLOUSFLOW_WHATSAPP_CONNECTOR_SECRET ODOO_DB_NAME; do
    val="$(grep -E "^${var}=" .env | cut -d= -f2- | tr -d '[:space:]' || true)"
    if [ -z "$val" ]; then
      fail "$var is empty or missing in .env"
    else
      ok "$var is set"
    fi
  done
  # Weak-secret heuristic: length only, never the value
  for var in POSTGRES_PASSWORD ODOO_ADMIN_PASSWD FLOUSFLOW_WHATSAPP_CONNECTOR_SECRET; do
    len="$(grep -E "^${var}=" .env | cut -d= -f2- | tr -d '[:space:]' | wc -c)"
    if [ "$len" -lt 17 ]; then
      warn "$var is shorter than 16 characters — use a long random secret"
    fi
  done
fi

# 3. Critical hardening is actually in place (guards against regressions)
if grep -q '127\.0\.0\.1:\${ODOO_HTTP_PORT' docker-compose.yml; then
  ok "web port is bound to 127.0.0.1 only"
else
  fail "web port is NOT bound to 127.0.0.1 in docker-compose.yml — fix before exposing anything"
fi
if grep -q '^list_db = False' odoo.conf; then
  ok "list_db = False in odoo.conf"
else
  warn "list_db is not False in odoo.conf — /web/database/manager will list databases"
fi

# 4. WhatsApp connector: optional, must not break a plain boot
if [ -d ./connector ]; then
  if [ -f ./connector/Dockerfile ]; then
    ok "./connector exists with a Dockerfile — enable with: docker compose --profile whatsapp up -d --build"
  else
    fail "./connector exists but has no Dockerfile"
  fi
else
  warn "./connector is missing — plain boot (web+db) is fine, WhatsApp stays off until you clone it and use --profile whatsapp"
fi
if grep -q 'profiles:' docker-compose.yml && grep -q 'whatsapp' docker-compose.yml; then
  ok "connector is behind the 'whatsapp' profile in docker-compose.yml"
else
  fail "connector has no 'whatsapp' profile — a plain up will fail without ./connector"
fi

# 5. Addons + ZATCA dependency (checked on disk; the image is checked again at install time)
if [ -d ./odoo-dev/custom-addons ]; then
  ok "custom-addons directory exists"
else
  fail "./odoo-dev/custom-addons is missing"
fi
if [ -d ./odoo-dev/custom-addons/flousflow_zatca ]; then
  if find /usr/lib/python3/dist-packages/odoo/addons ./odoo-dev/custom-addons -maxdepth 2 -type d -name l10n_sa_edi 2>/dev/null | grep -q .; then
    ok "l10n_sa_edi found — flousflow_zatca can be installed"
  else
    warn "l10n_sa_edi NOT found in custom-addons — tools/install-modules.sh will install the other 9 modules and skip flousflow_zatca (see README-INSTALL.md §3)"
  fi
fi

# 6. Docker available?
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  ok "docker + docker compose are available"
else
  warn "docker / docker compose not found on this machine — install Docker Engine + Compose v2 before deploying"
fi

echo "== Result: $FAIL failure(s), $WARN warning(s) =="
if [ "$FAIL" -gt 0 ]; then
  echo "Fix the FAIL items above, then re-run ./tools/preflight.sh"
  exit 1
fi
echo "Preflight passed. Next: docker compose up -d --build"
