"""Consumidor de exemplo 1: Sistema de E-commerce (não importa código do notify-service)."""

import http.server
import json
import os
import threading
import time

import httpx

BASE_URL = os.getenv("NOTIFY_BASE_URL", "http://127.0.0.1:8000")
API_KEY = "ecommerce-api-key"
HEADERS = {"X-API-Key": API_KEY}


class _WebhookReceiver(http.server.BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8")
        print(f"[ecommerce_demo][webhook-receiver] Recebido: {body}")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def log_message(self, format: str, *args: object) -> None:
        return  # Silencia logs padrão do BaseHTTPRequestHandler


def _poll_until_done(client: httpx.Client, notification_id: str) -> dict[str, object]:
    for _ in range(30):
        resp = client.get(f"/v1/notifications/{notification_id}", headers=HEADERS)
        resp.raise_for_status()
        data: dict[str, object] = resp.json()
        if data["status"] != "PENDING":
            return data
        time.sleep(0.2)
    return data


def main() -> None:
    """Executa o fluxo de confirmação de pedido do e-commerce."""
    server = http.server.HTTPServer(("127.0.0.1", 0), _WebhookReceiver)
    hook_port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()

    try:
        with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
            # 1. Cadastra o template específico do e-commerce
            tpl = client.post(
                "/v1/templates",
                headers=HEADERS,
                json={
                    "name": "pedido-confirmado",
                    "channel": "email",
                    "subject": "Pedido #{{ pedido_id }} confirmado!",
                    "body": "Olá {{ cliente }}, seu pedido #{{ pedido_id }} foi aprovado.",
                },
            )
            tpl.raise_for_status()
            print("[ecommerce_demo] Template 'pedido-confirmado' pronto.")

            # 2. Dispara e-mail com fallback para push (caso SMTP não esteja ativo)
            resp = client.post(
                "/v1/notifications",
                headers={**HEADERS, "Idempotency-Key": "pedido-9001-email"},
                json={
                    "channel": "email",
                    "recipient": "maria@loja.com",
                    "template": "pedido-confirmado",
                    "variables": {"pedido_id": "9001", "cliente": "Maria"},
                    "fallback_channels": ["push"],
                },
            )
            resp.raise_for_status()
            notif_id = resp.json()["id"]
            result = _poll_until_done(client, notif_id)
            print("[ecommerce_demo] Resultado e-mail/fallback:")
            print(json.dumps(result, indent=2, ensure_ascii=False))

            # 3. Dispara também um evento via webhook local
            hook_resp = client.post(
                "/v1/notifications",
                headers={**HEADERS, "Idempotency-Key": "pedido-9001-webhook"},
                json={
                    "channel": "webhook",
                    "recipient": f"http://127.0.0.1:{hook_port}/orders",
                    "template": "pedido-confirmado",
                    "variables": {"pedido_id": "9001", "cliente": "Maria"},
                },
            )
            hook_resp.raise_for_status()
            hook_result = _poll_until_done(client, hook_resp.json()["id"])
            print(f"[ecommerce_demo] Webhook status: {hook_result['status']}")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
