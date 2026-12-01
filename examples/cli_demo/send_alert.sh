#!/usr/bin/env bash
# Consumidor de exemplo 3: script CLI/cron usando apenas curl.
set -euo pipefail

BASE_URL="${NOTIFY_BASE_URL:-http://127.0.0.1:8000}"
API_KEY="${NOTIFY_API_KEY:-demo-api-key}"

echo "[cli_demo] Criando template de alerta..."
curl -sS -X POST "${BASE_URL}/v1/templates" \
  -H "X-API-Key: ${API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "alerta-sistema",
    "channel": "push",
    "subject": "Alerta: {{ servico }}",
    "body": "Evento registrado em {{ servico }}: {{ mensagem }}"
  }' > /dev/null

echo "[cli_demo] Enviando notificação..."
curl -sS -X POST "${BASE_URL}/v1/notifications" \
  -H "X-API-Key: ${API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "channel": "push",
    "recipient": "ops-team-device",
    "template": "alerta-sistema",
    "variables": { "servico": "backup-noturno", "mensagem": "Concluido com sucesso" }
  }'
echo ""
