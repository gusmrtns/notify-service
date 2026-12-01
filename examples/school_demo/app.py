"""Consumidor de exemplo 2: Sistema Acadêmico (não importa código do notify-service)."""

import json
import os
import time

import httpx

BASE_URL = os.getenv("NOTIFY_BASE_URL", "http://127.0.0.1:8000")
API_KEY = "school-api-key"
HEADERS = {"X-API-Key": API_KEY}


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
    """Executa o fluxo de aviso de nota lançada do sistema acadêmico."""
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        # 1. Cadastra template próprio do tenant school
        tpl = client.post(
            "/v1/templates",
            headers=HEADERS,
            json={
                "name": "nota-lancada",
                "channel": "sms",
                "subject": "Nota publicada - {{ disciplina }}",
                "body": "Olá {{ aluno }}, sua nota em {{ disciplina }} foi {{ nota }}.",
            },
        )
        tpl.raise_for_status()
        print("[school_demo] Template 'nota-lancada' pronto.")

        # 2. Envia aviso por SMS com fallback para Push
        resp = client.post(
            "/v1/notifications",
            headers=HEADERS,
            json={
                "channel": "sms",
                "recipient": "+5588999991234",
                "template": "nota-lancada",
                "variables": {
                    "aluno": "João",
                    "disciplina": "Reuso de Software",
                    "nota": "9.5",
                },
                "fallback_channels": ["push"],
            },
        )
        resp.raise_for_status()
        result = _poll_until_done(client, resp.json()["id"])
        print("[school_demo] Resultado da notificação:")
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
