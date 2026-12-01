# Arquitetura do `notify-service`

O `notify-service` segue a **Arquitetura Hexagonal (Ports & Adapters)** com direção estrita de dependências:

```
api  -->  application  -->  domain  <--  infrastructure
```

## Camadas

- **`src/notify/domain/`**: entidades puras (`Notification`, `Template`, `Tenant`, `DeliveryAttempt`), enumerações, exceções e portas (`Protocol`). Não possui dependências de frameworks externos.
- **`src/notify/application/`**: casos de uso (`SendNotificationUseCase`, `GetNotificationUseCase`, `ManageTemplatesUseCase`) e worker assíncrono (`NotificationWorker`). Orquestra o fluxo de enfileiramento, renderização e fallback.
- **`src/notify/infrastructure/`**:
  - **Canais (`channels/`):** `BaseChannel` (*Template Method*), `EmailSmtpChannel`, `WebhookHttpChannel`, `FakeSmsChannel`, `FakePushChannel` e `ChannelRegistry` (*Factory/Registry*).
  - **Resiliência (`resilience/`):** `RetryPolicy`, `CircuitBreaker` e `ResilientChannel` (*Decorator* que compõe Retry → Circuit Breaker → Canal).
  - **Persistência (`persistence/`):** `SQLiteNotificationRepository` com SQLAlchemy 2.0.
  - **Templates (`templating/`):** `JinjaTemplateRenderer`.
- **`src/notify/api/`**: camada HTTP com FastAPI, autenticação por `X-API-Key`, idempotência via `Idempotency-Key` e formato único de erro.

## Diagrama de Dependências

```mermaid
flowchart LR
    API["api (FastAPI)"] --> APP["application (Use Cases + Worker)"]
    APP --> DOM["domain (Entities + Ports)"]
    INFRA["infrastructure (Channels + Resilience + SQLite + Jinja2)"] --> DOM
```
