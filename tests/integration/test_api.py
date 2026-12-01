"""Testes de integração ponta a ponta da API HTTP (/v1/*)."""

from pathlib import Path

import httpx

from notify.config import Settings
from notify.main import create_app

HEADERS = {"X-API-Key": "demo-api-key"}


async def test_authentication_requires_valid_api_key(tmp_path: Path) -> None:
    """Requisições sem X-API-Key ou com chave inválida retornam 401 no formato padrão."""
    app = create_app(Settings(database_url=f"sqlite:///{tmp_path / 'auth.db'}"))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            resp_missing = await client.get("/v1/templates")
            assert resp_missing.status_code == 401
            assert resp_missing.json()["error"]["code"] == "UNAUTHORIZED"

            resp_invalid = await client.get("/v1/templates", headers={"X-API-Key": "wrong-key"})
            assert resp_invalid.status_code == 401
            assert resp_invalid.json()["error"]["code"] == "UNAUTHORIZED"


async def test_templates_notifications_idempotency_and_chaos_fallback(tmp_path: Path) -> None:
    """Valida ciclo completo: template -> envio -> consulta -> idempotência -> chaos/fallback."""
    app = create_app(Settings(database_url=f"sqlite:///{tmp_path / 'api.db'}"))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Criar e listar template
            tpl_resp = await client.post(
                "/v1/templates",
                headers=HEADERS,
                json={
                    "name": "boas-vindas",
                    "channel": "sms",
                    "subject": "Olá {{ nome }}",
                    "body": "Bem-vindo(a), {{ nome }}!",
                },
            )
            assert tpl_resp.status_code == 201
            assert tpl_resp.json()["name"] == "boas-vindas"

            list_tpl = await client.get("/v1/templates", headers=HEADERS)
            assert list_tpl.status_code == 200
            assert len(list_tpl.json()) == 1

            get_tpl = await client.get("/v1/templates/boas-vindas", headers=HEADERS)
            assert get_tpl.status_code == 200

            missing_tpl = await client.get("/v1/templates/nao-existe", headers=HEADERS)
            assert missing_tpl.status_code == 404
            assert missing_tpl.json()["error"]["code"] == "NOT_FOUND"

            # 2. Enviar notificação com idempotência
            notif_resp = await client.post(
                "/v1/notifications",
                headers={**HEADERS, "Idempotency-Key": "req-001"},
                json={
                    "channel": "sms",
                    "recipient": "+5588999990000",
                    "template": "boas-vindas",
                    "variables": {"nome": "Maria"},
                    "fallback_channels": ["push"],
                },
            )
            assert notif_resp.status_code == 202
            notif_id = notif_resp.json()["id"]

            dup_resp = await client.post(
                "/v1/notifications",
                headers={**HEADERS, "Idempotency-Key": "req-001"},
                json={
                    "channel": "sms",
                    "recipient": "+5588999990000",
                    "template": "boas-vindas",
                    "variables": {"nome": "Maria"},
                },
            )
            assert dup_resp.status_code == 202
            assert dup_resp.json()["id"] == notif_id

            await app.state.worker.drain()

            detail = await client.get(f"/v1/notifications/{notif_id}", headers=HEADERS)
            assert detail.status_code == 200
            assert detail.json()["status"] == "SENT"
            assert detail.json()["rendered_body"] == "Bem-vindo(a), Maria!"

            # 3. Simular falha 100% no SMS via chaos e validar fallback para Push
            chaos_resp = await client.patch(
                "/v1/channels/sms/chaos", json={"failure_rate": 1.0}
            )
            assert chaos_resp.status_code == 200

            fb_resp = await client.post(
                "/v1/notifications",
                headers=HEADERS,
                json={
                    "channel": "sms",
                    "recipient": "device-123",
                    "template": "boas-vindas",
                    "variables": {"nome": "João"},
                    "fallback_channels": ["push"],
                },
            )
            assert fb_resp.status_code == 202
            fb_id = fb_resp.json()["id"]

            await app.state.worker.drain()

            fb_detail = await client.get(f"/v1/notifications/{fb_id}", headers=HEADERS)
            assert fb_detail.status_code == 200
            assert fb_detail.json()["status"] == "FALLBACK_SENT"

            # 4. Listar notificações filtrando por status e consultar /v1/channels
            listed = await client.get("/v1/notifications?status=FALLBACK_SENT", headers=HEADERS)
            assert listed.status_code == 200
            assert len(listed.json()) == 1

            channels_resp = await client.get("/v1/channels")
            assert channels_resp.status_code == 200
            names = {c["channel"] for c in channels_resp.json()}
            assert {"email", "webhook", "sms", "push"}.issubset(names)
