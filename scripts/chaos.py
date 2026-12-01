"""Script CLI para simular falhas nos provedores fake durante a demonstração."""

import argparse
import json

import httpx


def main() -> None:
    """Ajusta failure_rate de um canal fake e exibe o estado dos circuit breakers."""
    parser = argparse.ArgumentParser(description="Controla injeção de falhas no notify-service")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="URL base do serviço")
    parser.add_argument("--channel", default="sms", choices=["sms", "push"], help="Canal fake")
    parser.add_argument(
        "--rate",
        type=float,
        required=True,
        help="Taxa de falha entre 0.0 (normal) e 1.0 (indisponível)",
    )
    args = parser.parse_args()

    with httpx.Client(base_url=args.base_url, timeout=5.0) as client:
        resp = client.patch(
            f"/v1/channels/{args.channel}/chaos",
            json={"failure_rate": args.rate},
        )
        resp.raise_for_status()
        print("Chaos atualizado:", json.dumps(resp.json(), ensure_ascii=False))

        channels = client.get("/v1/channels")
        channels.raise_for_status()
        print("Estado atual dos canais:")
        print(json.dumps(channels.json(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
