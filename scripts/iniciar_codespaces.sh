#!/usr/bin/env bash
# Desenvolvimento via porta privada do GitHub Codespaces (nao hospeda producao).
set -euo pipefail
if [[ -z "${CODESPACE_NAME:-}" || -z "${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-}" ]]; then
  echo "Este script deve ser executado dentro de um GitHub Codespace." >&2
  exit 1
fi
if [[ -z "${SUPABASE_URL:-}" || -z "${SUPABASE_PUBLISHABLE_KEY:-}" ]]; then
  echo "Configure os Codespaces Secrets SUPABASE_URL e SUPABASE_PUBLISHABLE_KEY." >&2
  exit 1
fi
ORIGEM="https://${CODESPACE_NAME}-8501.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}"
echo "Iniciando BotWhats pela porta 8501. Confira na aba PORTS que a visibilidade e PRIVATE." >&2
exec python iniciar.py --origin "$ORIGEM" --port 8501 --behind-tls-proxy
