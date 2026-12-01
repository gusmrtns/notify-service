# Guia da API (`notify-service`)

A especificação OpenAPI interativa (Swagger UI) fica disponível em **`/docs`** quando o serviço está em execução.

## Autenticação e Cabeçalhos

- **`X-API-Key`** *(obrigatório nos endpoints `/v1/notifications` e `/v1/templates`)*: identifica o *tenant* consumidor.
- **`Idempotency-Key`** *(opcional em `POST /v1/notifications`)*: evita duplicidade em retentativas de rede.

## Endpoints Principais

| Método | Rota | Descrição |
|---|---|---|
| `POST` | `/v1/notifications` | Enfileira notificação para envio assíncrono (`202 Accepted`) |
| `GET` | `/v1/notifications/{id}` | Consulta status (`PENDING`, `SENT`, `FALLBACK_SENT`, `FAILED`) e tentativas |
| `GET` | `/v1/notifications` | Lista notificações do *tenant* com filtro `status`, `limit` e `offset` |
| `POST` | `/v1/templates` | Cria ou atualiza um template Jinja2 (`201 Created`) |
| `GET` | `/v1/templates` | Lista templates do *tenant* |
| `GET` | `/v1/templates/{name}` | Detalha um template pelo nome |
| `GET` | `/v1/channels` | Lista canais habilitados e estado do Circuit Breaker |
| `PATCH` | `/v1/channels/{name}/chaos` | Ajusta `failure_rate` (`0.0` a `1.0`) em canais simulados |
| `GET` | `/health/live` | Liveness probe |
| `GET` | `/health/ready` | Readiness probe (verifica conexão com o banco) |

## Formato Padrão de Erro

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Template 'boas-vindas' not found",
    "details": null
  }
}
```
