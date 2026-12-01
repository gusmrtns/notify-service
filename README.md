# notify-service

Serviço reutilizável de envio de notificações multicanal com resiliência (**Retry**, **Circuit Breaker** e **Fallback**), desenvolvido como **Trabalho 2** da disciplina **QXD0068 – Reuso de Software** (Universidade Federal do Ceará – Campus Quixadá).

## Contexto Acadêmico

- **Instituição:** Universidade Federal do Ceará (UFC) – Campus Quixadá
- **Disciplina:** QXD0068 – Reuso de Software
- **Professor:** Francisco Victor da Silva Pinheiro
- **Abordagem escolhida:** Opção A – Serviço Reutilizável (Microsserviço REST)
- **Licença:** MIT

## Objetivo

Projetar e implementar um artefato de software explicitamente voltado para reuso, aplicando conceitos de SOA/Microsserviços e padrões arquiteturais de resiliência. O `notify-service` centraliza o envio de notificações para diferentes sistemas consumidores (multi-tenancy via API Key), oferecendo suporte a múltiplos canais de entrega, templates reutilizáveis e tolerância a falhas de provedores externos.

## Arquitetura

O projeto adota a **Arquitetura Hexagonal (Ports & Adapters)** (`api → application → domain ← infrastructure`):

- **Domain (`src/notify/domain/`):** entidades puras, regras de ciclo de vida e portas (`Protocol`) sem dependência de frameworks.
- **Application (`src/notify/application/`):** casos de uso (`SendNotificationUseCase`, `GetNotificationUseCase`, `ManageTemplatesUseCase`) e worker assíncrono (`NotificationWorker`).
- **Infrastructure (`src/notify/infrastructure/`):** adaptadores de canais (`EmailSmtpChannel`, `WebhookHttpChannel`, `FakeSmsChannel`, `FakePushChannel`), registro extensível (`ChannelRegistry`), persistência em SQLite/SQLAlchemy, renderização Jinja2 e mecanismos de resiliência (`RetryPolicy`, `CircuitBreaker`, `ResilientChannel`).
- **API (`src/notify/api/`):** interface REST versionada (`/v1`) com FastAPI e documentação OpenAPI/Swagger em `/docs`.

## Stack Tecnológica

- **Linguagem:** Python 3.12+
- **Framework Web:** FastAPI
- **Persistência:** SQLite + SQLAlchemy
- **Templates:** Jinja2
- **Qualidade e Testes:** pytest, pytest-asyncio, ruff, mypy
- **Empacotamento e CI:** Docker, Docker Compose, GitHub Actions

## Como Executar

### 1. Localmente com Python (Git Bash / Windows)

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -e ".[dev]"

# Popular tenants de demonstração (demo, ecommerce, school)
python scripts/seed_tenants.py

# Subir o servidor
uvicorn notify.main:app --reload
```

Acesse:
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **Health check:** `http://127.0.0.1:8000/health/live` e `http://127.0.0.1:8000/health/ready`

### 2. Com Docker Compose (inclui Mailpit para captura de e-mails)

```bash
docker compose up --build
```

- API: `http://localhost:8000/docs`
- Mailpit UI: `http://localhost:8025`

## Testes e Qualidade

```bash
pytest -v
ruff check src tests examples scripts
mypy src
```

## Demonstração de Reuso e Resiliência

Com o servidor rodando e os tenants populados (`python scripts/seed_tenants.py`), execute os consumidores independentes em outro terminal:

```bash
# Consumidor 1: E-commerce (e-mail com fallback + webhook local)
python examples/ecommerce_demo/app.py

# Consumidor 2: Sistema Acadêmico (SMS com fallback para push)
python examples/school_demo/app.py

# Consumidor 3: Script CLI via curl
bash examples/cli_demo/send_alert.sh
```

Para simular indisponibilidade do provedor de SMS ao vivo e observar a abertura do Circuit Breaker e o fallback automático:

```bash
python scripts/chaos.py --channel sms --rate 1.0
python examples/school_demo/app.py
python scripts/chaos.py --channel sms --rate 0.0
```

## Documentação Adicional

- [Guia de Arquitetura](docs/architecture.md)
- [Guia da API](docs/api.md)
- [Como adicionar um novo canal](docs/extending.md)
- [Relatório Técnico](docs/relatorio/relatorio.md)
- [Roteiro da Apresentação](docs/apresentacao/roteiro.md)
- [Registros de Decisão Arquitetural (ADRs)](docs/adr/)
