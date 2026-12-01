# Como estender o `notify-service` com um novo canal

O `notify-service` aplica os padrões **Template Method** (`BaseChannel`), **Ports & Adapters** (`NotificationChannel`) e **Factory / Registry** (`ChannelRegistry`). Graças a essa combinação e ao princípio **Open/Closed**, adicionar um novo canal de entrega (por exemplo, **Telegram**) não exige alterar o núcleo de domínio nem a lógica de resiliência.

## Passo 1: Criar a classe do canal

Crie um novo arquivo em `src/notify/infrastructure/channels/telegram.py` herdando de `BaseChannel` e implementando apenas o método `_deliver()`:

```python
from notify.infrastructure.channels.base import BaseChannel


class TelegramChannel(BaseChannel):
    """Exemplo de novo canal plugável (Template Method + Strategy)."""

    def __init__(self, bot_token: str = "fake-token") -> None:
        super().__init__(name="telegram")
        self.bot_token = bot_token
        self.sent_messages: list[dict[str, str]] = []

    async def _deliver(self, recipient: str, subject: str, body: str) -> None:
        # Aqui entraria a chamada HTTP para a API do Telegram Bot
        self.sent_messages.append(
            {"recipient": recipient, "subject": subject, "body": body}
        )
```

## Passo 2: Registrar no `ChannelRegistry`

No arquivo `src/notify/infrastructure/channels/registry.py`, registre a fábrica do novo canal:

```python
registry.register_factory("telegram", lambda cfg: TelegramChannel())
```

## Passo 3: Habilitar em `config/channels.yaml`

Adicione a entrada de configuração externa com as políticas de Retry e Circuit Breaker:

```yaml
channels:
  telegram:
    enabled: true
    retry:
      max_attempts: 3
      base_delay_ms: 200
    breaker:
      failure_threshold: 5
      recovery_timeout_s: 30
```

## Resultado

Automaticamente, o novo canal passa a:
- Ser validado pelo esqueleto de `BaseChannel.send()` (**Template Method**);
- Ser protegido por **Retry** e **Circuit Breaker** via `ResilientChannel` (**Decorator**);
- Aparecer em `GET /v1/channels` com o estado do seu Circuit Breaker.
