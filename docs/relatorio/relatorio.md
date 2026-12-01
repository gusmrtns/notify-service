# Relatório Técnico – Desenvolvimento de Serviço Reutilizável (`notify-service`)

**Universidade Federal do Ceará (UFC) – Campus Quixadá**  
**Disciplina:** QXD0068 – Reuso de Software  
**Professor:** Francisco Victor da Silva Pinheiro  
**Trabalho 2:** Desenvolvimento de Serviço Reutilizável  
**Autores:** Francisco Gustavo Martins de Sousa - 511779
**Data:** Dezembro de 2026

---

## 1. Introdução

O desenvolvimento de sistemas de software modernos envolve frequentemente a implementação de funcionalidades transversais que se repetem em diferentes domínios de aplicação, tais como autenticação, auditoria, cálculo de frete e envio de notificações. Quando cada sistema reimplementa essas capacidades de forma isolada, ocorre duplicação de esforço, inconsistência de comportamento, aumento do custo de manutenção e maior exposição a falhas na integração com provedores externos.

No contexto do Módulo 3 da disciplina **QXD0068 – Reuso de Software**, estudam-se tecnologias voltadas à construção sistemática de artefatos reutilizáveis, destacando-se duas abordagens principais: o desenvolvimento de **serviços reutilizáveis** (baseados em Arquitetura Orientada a Serviços — SOA e Microsserviços) e a construção de **frameworks ou bibliotecas**.

Para este trabalho, optou-se pela **Opção A – Serviço Reutilizável**, materializada no projeto **`notify-service`**: um microsserviço REST genérico para envio assíncrono de notificações multicanal com tolerância a falhas. A escolha pela abordagem de serviço justifica-se por três fatores principais:

1. **Reuso independente de linguagem e plataforma:** por expor uma interface HTTP/JSON padronizada, o serviço pode ser consumido por aplicações escritas em Python, JavaScript, Java, Go ou até scripts de linha de comando (`curl`), sem acoplamento binário ou necessidade de copiar código-fonte.
2. **Isolamento de variabilidade e segredos de infraestrutura:** credenciais SMTP, políticas de retentativa (_retry_), limiares de _Circuit Breaker_ e formatação de mensagens ficam encapsulados no serviço, protegendo os sistemas consumidores contra mudanças nos provedores.
3. **Demonstração prática de resiliência:** a comunicação em rede com provedores externos (servidores SMTP, webhooks HTTP, gateways de SMS e Push) é naturalmente sujeita a falhas transitórias e indisponibilidades, tornando concreto o uso de padrões arquiteturais de resiliência exigidos pelo enunciado.

O objetivo deste relatório é apresentar a solução proposta, detalhar sua arquitetura Hexagonal e tecnologias utilizadas, analisar os padrões de reuso e resiliência aplicados no código-fonte, demonstrar a reutilização prática em múltiplos contextos de consumo e sintetizar as lições aprendidas.

---

## 2. Descrição da Solução Proposta

O **`notify-service`** é um microsserviço responsável por receber solicitações de envio de notificações, renderizar o conteúdo da mensagem a partir de templates reutilizáveis, enfileirar o processamento de forma assíncrona e realizar a entrega por meio de canais configuráveis (**E-mail**, **Webhook HTTP**, **SMS simulado** e **Push simulado**).

### 2.1 Funcionalidades Principais

- **Entrega multicanal extensível:** suporte nativo a envio de e-mails via protocolo SMTP (`EmailSmtpChannel`), disparo de requisições HTTP POST para webhooks (`WebhookHttpChannel`) e provedores simulados de SMS (`FakeSmsChannel`) e Push (`FakePushChannel`) com taxa de falha configurável para testes e demonstrações de resiliência.
- **Templates reutilizáveis com variáveis:** cada sistema consumidor pode cadastrar e consultar modelos de mensagens utilizando sintaxe Jinja2 (por exemplo, `"Olá {{ nome }}, seu pedido #{{ pedido_id }} foi aprovado."`), evitando que a lógica de formatação textual fique duplicada nos clientes.
- **Multi-tenancy via API Key:** cada sistema consumidor é representado como um _tenant_ autenticado pelo cabeçalho `X-API-Key`, garantindo isolamento lógico de templates e histórico de notificações no mesmo serviço compartilhado.
- **Processamento assíncrono (`202 Accepted`):** ao receber um pedido válido em `POST /v1/notifications`, a API persiste a notificação com status inicial `PENDING`, coloca-a em uma fila interna (`asyncio.Queue`) e responde imediatamente ao cliente, enquanto um _worker_ em segundo plano realiza as tentativas de entrega.
- **Idempotência:** o cabeçalho opcional `Idempotency-Key` impede que retentativas de rede do cliente gerem notificações duplicadas para o mesmo evento de negócio.
- **Rastreabilidade de tentativas:** cada notificação mantém o histórico completo de tentativas (`DeliveryAttempt`), registrando canal utilizado, sucesso ou falha, número da tentativa, mensagem de erro e carimbo de data/hora, além de transições explícitas de estado (`PENDING` → `SENT`, `FALLBACK_SENT` ou `FAILED`).
- **Configuração externa e observabilidade:** canais ativos, parâmetros SMTP e políticas de Retry/Circuit Breaker são carregados de `config/channels.yaml` e variáveis de ambiente (`.env`), complementados pelos endpoints `/health/live`, `/health/ready` e `/v1/channels`.

### 2.2 Contrato da API REST

A API é versionada sob o prefixo `/v1` e documentada automaticamente via OpenAPI/Swagger UI em `/docs`. Todas as respostas de erro seguem um envelope JSON único (`{"error": {"code", "message", "details"}}`).

| Método  | Rota                        | Descrição                                                             | Código HTTP    |
| ------- | --------------------------- | --------------------------------------------------------------------- | -------------- |
| `POST`  | `/v1/notifications`         | Solicita envio assíncrono de notificação (aceita `Idempotency-Key`)   | `202 Accepted` |
| `GET`   | `/v1/notifications/{id}`    | Consulta status atual, conteúdo renderizado e histórico de tentativas | `200 OK`       |
| `GET`   | `/v1/notifications`         | Lista notificações do _tenant_ com paginação e filtro por `status`    | `200 OK`       |
| `POST`  | `/v1/templates`             | Cria ou atualiza um template reutilizável do _tenant_                 | `201 Created`  |
| `GET`   | `/v1/templates`             | Lista todos os templates cadastrados pelo _tenant_                    | `200 OK`       |
| `GET`   | `/v1/templates/{name}`      | Detalha um template específico pelo nome                              | `200 OK`       |
| `GET`   | `/v1/channels`              | Lista os canais habilitados e o estado do Circuit Breaker de cada um  | `200 OK`       |
| `PATCH` | `/v1/channels/{name}/chaos` | Ajusta `failure_rate` em provedores simulados (para testes/demo)      | `200 OK`       |
| `GET`   | `/health/live`              | Sonda de _liveness_ (aplicação ativa)                                 | `200 OK`       |
| `GET`   | `/health/ready`             | Sonda de _readiness_ (conectividade com o banco SQLite)               | `200` / `503`  |

### 2.3 Exemplo de Requisição e Resposta

**Requisição (`POST /v1/notifications`):**

```http
POST /v1/notifications HTTP/1.1
X-API-Key: ecommerce-api-key
Idempotency-Key: pedido-9001-email
Content-Type: application/json

{
  "channel": "email",
  "recipient": "maria@loja.com",
  "template": "pedido-confirmado",
  "variables": { "pedido_id": "9001", "cliente": "Maria" },
  "fallback_channels": ["push"]
}
```

**Resposta imediata (`202 Accepted`):**

```json
{
  "id": "0d6f6c0e-7b2a-4c3e-9a11-8f2c4e1b9a00",
  "status": "PENDING",
  "channel": "email",
  "created_at": "2026-12-01T02:10:00Z"
}
```

---

## 3. Arquitetura e Tecnologias Utilizadas

### 3.1 Estilo Arquitetural: Arquitetura Hexagonal (Ports & Adapters)

Para maximizar o potencial de reuso interno e externo do serviço, adotou-se a **Arquitetura Hexagonal (Ports & Adapters)** organizada em quatro camadas com direção estrita de dependências: `api → application → domain ← infrastructure`.

- **Domain (`src/notify/domain/`):** contém as entidades puras (`Notification`, `Template`, `Tenant`, `DeliveryAttempt`), enumerações (`NotificationStatus`, `ChannelType`, `CircuitState`), exceções de negócio (`TransientError`, `PermanentError`, `CircuitOpenError`) e as **portas** (`NotificationChannel`, `NotificationRepository`, `TemplateRenderer`, `ChannelProvider`, `Clock`). Essa camada **não importa** nenhum framework web, ORM ou biblioteca externa — propriedade verificada automaticamente por um teste baseado em análise de árvore sintática (AST) em `tests/unit/test_domain.py`.
- **Application (`src/notify/application/`):** implementa os casos de uso (`SendNotificationUseCase`, `GetNotificationUseCase`, `ManageTemplatesUseCase`) e o consumidor assíncrono (`NotificationWorker`). Depende exclusivamente das interfaces definidas no domínio.
- **Infrastructure (`src/notify/infrastructure/`):** fornece os **adaptadores** concretos que implementam as portas do domínio: canais de entrega (`EmailSmtpChannel`, `WebhookHttpChannel`, `FakeSmsChannel`, `FakePushChannel`), registro de canais (`ChannelRegistry`), componentes de resiliência (`RetryPolicy`, `CircuitBreaker`, `ResilientChannel`), persistência (`SQLiteNotificationRepository` com SQLAlchemy) e renderização (`JinjaTemplateRenderer`).
- **API (`src/notify/api/`):** camada de entrada HTTP construída com FastAPI, responsável apenas por validação de payloads Pydantic, autenticação por `X-API-Key`, extração de `Idempotency-Key`, tratamento padronizado de erros e tradução entre DTOs HTTP e casos de uso.

```mermaid
flowchart TB
    Consumers["Sistemas Consumidores (E-commerce, Acadêmico, CLI)"] -->|"HTTP/JSON + X-API-Key"| API["Camada API (FastAPI: routers, schemas, auth, erros)"]
    API --> App["Camada Application (SendNotification, GetNotification, ManageTemplates, Worker)"]
    App -->|"usa portas"| Domain["Camada Domain (Entidades + Ports: NotificationChannel, Repository, TemplateRenderer)"]
    Infra["Camada Infrastructure (Adaptadores)"] -->|"implementa portas"| Domain
    subgraph Infra
        Channels["Canais: EmailSMTP · WebhookHTTP · FakeSMS · FakePush"]
        Resilience["Resiliência (Decorator): Retry -> CircuitBreaker -> Canal"]
        Persistence["Persistência: SQLiteNotificationRepository (SQLAlchemy)"]
        Templating["Templates: JinjaTemplateRenderer"]
    end
```

### 3.2 Fluxo de Processamento e Entrega

1. O sistema consumidor envia `POST /v1/notifications` com `X-API-Key` e payload JSON.
2. A camada `api` autentica o _tenant_, verifica o header opcional `Idempotency-Key` e delega ao `SendNotificationUseCase.enqueue()`.
3. O caso de uso valida a existência do canal e do template, renderiza assunto e corpo via `TemplateRenderer`, persiste a notificação como `PENDING` no SQLite, insere `(tenant_id, notification_id)` na fila `asyncio.Queue` e retorna `202 Accepted`.
4. O `NotificationWorker` retira o item da fila e invoca `SendNotificationUseCase.deliver()`.
5. O canal selecionado é encapsulado pelo decorator `ResilientChannel`, executando a composição **Retry → Circuit Breaker → Canal concreto**.
6. Em caso de sucesso no canal principal, o status é atualizado para `SENT`. Se as tentativas se esgotarem ou o Circuit Breaker estiver aberto (`CircuitOpenError`), o caso de uso percorre `fallback_channels` em ordem; havendo entrega bem-sucedida em um canal alternativo, o status torna-se `FALLBACK_SENT`. Caso todos falhem, o status final é `FAILED`.

### 3.3 Stack Tecnológica e Justificativas

| Camada             | Tecnologia                                 | Justificativa da Escolha                                                                                                                                                     |
| ------------------ | ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Linguagem          | **Python 3.12+** (executado em 3.15.2)     | Alta legibilidade, tipagem estática gradual (_type hints_) e produtividade para prototipação limpa.                                                                          |
| Framework Web      | **FastAPI**                                | Geração automática de documentação OpenAPI/Swagger (`/docs`), validação declarativa com Pydantic v2 e suporte nativo a `async/await`.                                        |
| Persistência       | **SQLite + SQLAlchemy 2.0**                | Zero configuração externa no ambiente local, mantendo portabilidade para PostgreSQL via porta `NotificationRepository`.                                                      |
| Templates          | **Jinja2**                                 | Padrão consolidado no ecossistema Python, com `StrictUndefined` para detectar variáveis ausentes antes do envio.                                                             |
| Cliente HTTP       | **httpx**                                  | Suporte assíncrono para entrega de webhooks e facilidade de teste com `ASGITransport` e `MockTransport`.                                                                     |
| Resiliência        | **Implementação própria**                  | Código enxuto e transparente (~60–110 linhas por módulo), ideal para explicar e depurar os padrões no relatório, em comparação a bibliotecas como `tenacity` ou `pybreaker`. |
| Qualidade e Testes | **pytest, pytest-asyncio, ruff, mypy**     | Garantia de tipagem estrita, padronização de estilo e execução determinística de testes unitários, de integração e de resiliência.                                           |
| Empacotamento e CI | **Docker, Docker Compose, GitHub Actions** | Reprodutibilidade em ambiente isolado (incluindo Mailpit para captura SMTP) e verificação automática de lint, tipos e testes a cada _push_.                                  |

---

## 4. Padrões de Reuso e Resiliência Aplicados

Esta seção detalha os padrões arquiteturais e de projeto aplicados no `notify-service`, evidenciando onde cada padrão reside no código-fonte e qual problema de reuso ou confiabilidade ele resolve.

### 4.1 Padrões Arquiteturais de Resiliência

| Padrão                                   | Localização no Código                                                  | Problema Resolvido                                                                                                                                                                                                                                      |
| ---------------------------------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Retry (Backoff Exponencial + Jitter)** | `src/notify/infrastructure/resilience/retry.py`                        | Supera falhas transitórias (`TransientError`, como timeouts ou HTTP 503) espaçando as tentativas exponencialmente com _jitter_ para evitar sobrecarga simultânea (_thundering herd_). Erros permanentes (`PermanentError`) não são retentados.          |
| **Circuit Breaker**                      | `src/notify/infrastructure/resilience/circuit_breaker.py`              | Monitora falhas por canal através da máquina de estados `CLOSED`, `OPEN` e `HALF_OPEN`. Ao atingir o limiar (`failure_threshold`), abre o circuito e falha rápido (`CircuitOpenError`), poupando recursos e evitando martelar um provedor indisponível. |
| **Fallback entre Canais**                | `src/notify/application/send_notification.py`                          | Quando o canal principal falha definitivamente ou está com o circuito aberto, percorre automaticamente `fallback_channels` para assegurar que o usuário receba a notificação por uma via alternativa.                                                   |
| **Idempotência**                         | `src/notify/api/middleware/idempotency.py` + `SendNotificationUseCase` | Garante que retentativas de requisição HTTP com a mesma `Idempotency-Key` retornem a notificação original sem reenviar mensagens duplicadas.                                                                                                            |

#### Máquina de Estados do Circuit Breaker

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN : failure_count >= failure_threshold
    OPEN --> HALF_OPEN : tempo decorrido >= recovery_timeout_s
    HALF_OPEN --> CLOSED : half_open_successes >= half_open_max_calls
    HALF_OPEN --> OPEN : falha em chamada de teste
```

#### Trecho de Código 1 – `CircuitBreaker` (`src/notify/infrastructure/resilience/circuit_breaker.py`)

```python
class CircuitBreaker:
    """Máquina de estados CLOSED -> OPEN -> HALF_OPEN por provedor/canal."""

    @property
    def state(self) -> CircuitState:
        """Retorna o estado atual, promovendo OPEN -> HALF_OPEN se o timeout expirou."""
        if (
            self._state == CircuitState.OPEN
            and self._opened_at is not None
            and (self._clock.now() - self._opened_at) >= self.recovery_timeout_s
        ):
            self._state = CircuitState.HALF_OPEN
            self._half_open_calls = 0
            self._half_open_successes = 0
        return self._state

    def record_failure(self, exc: Exception) -> None:
        """Registra falha transitória; erros permanentes de payload não abrem o circuito."""
        if isinstance(exc, PermanentError):
            return
        if self._state == CircuitState.HALF_OPEN:
            self._trip_open()
            return
        self._failure_count += 1
        if self._failure_count >= self.failure_threshold:
            self._trip_open()
```

### 4.2 Padrões de Projeto para Reuso e Extensibilidade

| Padrão                           | Localização no Código                                        | Papel no Reuso                                                                                                                                                                                                       |
| -------------------------------- | ------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Ports & Adapters (Hexagonal)** | `src/notify/domain/ports.py`                                 | Isola o núcleo de domínio por meio de interfaces `Protocol` (`NotificationChannel`, `NotificationRepository`, `TemplateRenderer`, `Clock`), permitindo trocar banco de dados ou provedores sem alterar casos de uso. |
| **Template Method**              | `src/notify/infrastructure/channels/base.py`                 | `BaseChannel.send()` define o algoritmo invariante (validar destinatário/corpo → entregar → registrar log), delegando apenas `_deliver()` às subclasses.                                                             |
| **Strategy**                     | `src/notify/infrastructure/channels/*.py`                    | Cada canal (`EmailSmtpChannel`, `WebhookHttpChannel`, `FakeSmsChannel`, `FakePushChannel`) encapsula uma estratégia intercambiável de entrega.                                                                       |
| **Decorator**                    | `src/notify/infrastructure/resilience/resilient_channel.py`  | `ResilientChannel` envolve qualquer `NotificationChannel` adicionando Retry e Circuit Breaker de forma ortogonal, eliminando duplicação de código de resiliência nos adaptadores.                                    |
| **Factory / Registry**           | `src/notify/infrastructure/channels/registry.py`             | `ChannelRegistry` descobre e instancia canais habilitados a partir do YAML, respeitando o princípio _Open/Closed_ (novos canais não exigem `if/else` central).                                                       |
| **Repository**                   | `src/notify/infrastructure/persistence/sqlite_repository.py` | Encapsula consultas e mapeamento ORM/Domínio atrás da porta `NotificationRepository`.                                                                                                                                |
| **Dependency Injection**         | `src/notify/api/dependencies.py`                             | Utiliza `FastAPI Depends` para injetar repositórios, casos de uso e autenticação de _tenant_, simplificando testes e substituição de implementações.                                                                 |
| **Configuração Externa**         | `src/notify/config.py` + `config/channels.yaml`              | Permite alterar políticas de retry, limiares de Circuit Breaker e canais ativos sem modificar ou recompilar código.                                                                                                  |

#### Trecho de Código 2 – Template Method (`src/notify/infrastructure/channels/base.py`)

```python
class BaseChannel(ABC):
    """Classe base abstrata para canais de notificação (Padrão Template Method)."""

    async def send(self, recipient: str, subject: str, body: str) -> None:
        """Executa o fluxo padrão de validação e entrega da notificação."""
        self._validate(recipient, body)
        logger.debug("Sending notification via channel=%s recipient=%s", self.name, recipient)
        await self._deliver(recipient, subject, body)
        logger.info("Notification delivered via channel=%s recipient=%s", self.name, recipient)

    @abstractmethod
    async def _deliver(self, recipient: str, subject: str, body: str) -> None:
        """Entrega efetivamente a mensagem no provedor específico do canal."""
        ...
```

#### Trecho de Código 3 – Decorator de Resiliência (`src/notify/infrastructure/resilience/resilient_channel.py`)

```python
class ResilientChannel:
    """Decorator de resiliência: Retry -> Circuit Breaker -> Canal concreto."""

    def __init__(
        self,
        inner: NotificationChannel,
        retry_policy: RetryPolicy,
        circuit_breaker: CircuitBreaker,
    ) -> None:
        self.inner = inner
        self.retry_policy = retry_policy
        self.circuit_breaker = circuit_breaker

    async def send(self, recipient: str, subject: str, body: str) -> None:
        """Executa o envio composto por Retry (externo) e Circuit Breaker (interno)."""

        async def _attempt() -> None:
            await self.circuit_breaker.call(
                lambda: self.inner.send(recipient, subject, body)
            )

        await self.retry_policy.execute(_attempt)
```

---

## 5. Demonstração da Reutilização

O potencial de reutilização do `notify-service` foi validado em duas dimensões complementares: **(1) reuso por consumo em múltiplos sistemas independentes** e **(2) reuso por extensão de novos canais**.

### 5.1 Múltiplos Sistemas Consumidores (`examples/`)

Foram implementados três clientes completamente independentes na pasta `examples/`, operando contra a mesma instância em execução do `notify-service` (populada via `scripts/seed_tenants.py`), cada um com seu próprio _tenant_, API Key e templates:

1. **Sistema de E-commerce (`examples/ecommerce_demo/app.py`):** autentica-se com `ecommerce-api-key`, registra o template `pedido-confirmado` e dispara uma confirmação de pedido por e-mail com fallback automático para `push`, além de notificar um receptor HTTP local via canal `webhook`.
2. **Sistema Acadêmico (`examples/school_demo/app.py`):** autentica-se com `school-api-key`, registra o template `nota-lancada` e envia avisos de publicação de notas por `sms` com fallback para `push`. Quando o script `scripts/chaos.py --channel sms --rate 1.0` simula queda do provedor de SMS, o serviço abre o Circuit Breaker do canal `sms` e entrega automaticamente via `push` (`FALLBACK_SENT`).
3. **Script CLI / Automação (`examples/cli_demo/send_alert.sh`):** demonstra que até ferramentas sem SDK Python podem reutilizar o serviço diretamente via `curl`, disparando alertas operacionais pelo canal `push`.

### 5.2 Métricas Reais de Reuso

Para quantificar o ganho obtido com o reuso do serviço, mediram-se as linhas de código (LOC) e o impacto de manutenção entre o núcleo do serviço e os consumidores:

| Artefato                                   | Arquivos / Linhas de Código | Código copiado do serviço | Arquivos do serviço alterados |
| ------------------------------------------ | --------------------------: | ------------------------: | ----------------------------: |
| **`notify-service` (`src/notify/`)**       |  42 arquivos / 2.118 linhas |                         — |                             — |
| **Consumidor 1: `ecommerce_demo/app.py`**  |      1 arquivo / 100 linhas |                  0 linhas |                         **0** |
| **Consumidor 2: `school_demo/app.py`**     |       1 arquivo / 65 linhas |                  0 linhas |                         **0** |
| **Consumidor 3: `cli_demo/send_alert.sh`** |       1 arquivo / 29 linhas |                  0 linhas |                         **0** |

Observa-se que o segundo e o terceiro sistemas consumidores exigiram **zero alterações no código do `notify-service`** e apenas dezenas de linhas de integração HTTP para herdar fila assíncrona, renderização Jinja2, idempotência, Retry, Circuit Breaker e Fallback.

### 5.3 Reuso por Extensão: Adicionando um Novo Canal

Conforme documentado em `docs/extending.md` e validado pelo teste automatizado `tests/unit/test_extending_channel.py`, adicionar um novo canal (como `telegram`) requer apenas:

1. Criar **1 classe** herdando de `BaseChannel` e implementando `_deliver()`;
2. Registrar a fábrica em `ChannelRegistry.register_factory(...)`;
3. Adicionar **1 entrada** em `config/channels.yaml`.

Automaticamente, o novo canal herda a validação do _Template Method_, o encapsulamento por `ResilientChannel` (Retry + Circuit Breaker) e a exposição de telemetria em `GET /v1/channels`.

### 5.4 Resultados dos Testes Automatizados e de Resiliência

A suíte automatizada (`pytest -v`) executa **20 testes**, todos aprovados após a última alteração, além de verificação estática limpa com `ruff` e `mypy`:

| Categoria                                                                                    | Quantidade | O que foi validado                                                                                                                                                                                 | Resultado    |
| -------------------------------------------------------------------------------------------- | ---------: | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| **Testes de Domínio (`tests/unit/test_domain.py`)**                                          |          4 | Ciclo de vida de `Notification`, entidades, exceções e ausência de imports de infraestrutura via AST                                                                                               | **4 passed** |
| **Testes de Canais e Extensão (`tests/unit/test_channels.py`, `test_extending_channel.py`)** |          7 | Leitura YAML, protocolo SMTP real em stub local, Webhook (`200`/`503`/`400`), fakes, `ChannelRegistry` e extensão com novo canal                                                                   | **7 passed** |
| **Testes de Resiliência (`tests/resilience/test_resilience_scenarios.py`)**                  |          5 | (1) Retry resolve após 2 falhas; (2) Breaker abre e falha rápido; (3) `HALF_OPEN` fecha após recuperação; (4) Fallback entrega quando primário cai; (5) `PermanentError` não dispara Retry/Breaker | **5 passed** |
| **Testes de Integração (`tests/integration/`)**                                              |          4 | Fluxo completo sem HTTP (SQLite + Worker + Fallback) e API ponta a ponta (`/health/*`, `/v1/templates`, `/v1/notifications`, `/v1/channels`, `X-API-Key`, `Idempotency-Key`, chaos)                | **4 passed** |
| **Total (`pytest` + `ruff` + `mypy`)**                                                       |     **20** | **20 passed (2,08 s)** · `ruff`: 0 erros · `mypy`: 0 erros em 42 arquivos                                                                                                                          | **Aprovado** |

---

## 6. Conclusão

O desenvolvimento do **`notify-service`** demonstrou na prática como a combinação entre **SOA/Microsserviços** e **Arquitetura Hexagonal** produz um artefato de software com alto grau de reutilização. Ao expor um contrato REST pequeno, versionado e bem documentado, o serviço permitiu atender domínios distintos (e-commerce, sistema acadêmico e scripts CLI) sem duplicação de código e sem modificações no servidor.

### Lições Aprendidas e Benefícios Alcançados

- **Separação clara entre núcleo e adaptadores:** manter `src/notify/domain/` livre de frameworks facilitou testes unitários rápidos e tornou transparente a substituição de provedores.
- **Composição ortogonal de resiliência:** implementar `RetryPolicy` e `CircuitBreaker` como componentes independentes compostos pelo decorator `ResilientChannel` evitou replicar lógica de tolerância a falhas dentro de cada canal.
- **Testabilidade determinística:** o uso de relógio injetável (`Clock` / `FakeClock`) e função de espera substituível eliminou `sleep` reais nos testes de resiliência, garantindo execução rápida e reproduzível.
- **Documentação como parte do produto:** OpenAPI/Swagger automático, registros de decisão arquitetural (`docs/adr/`), guia de extensão e exemplos executáveis reduzem a barreira de adoção por novos consumidores.

### Limitações e Trabalhos Futuros

Como decisões conscientes de escopo do MVP, o serviço utiliza fila em memória (`asyncio.Queue`) e persistência em SQLite. Em evoluções futuras para ambientes distribuídos de alta escala, a própria arquitetura facilita substituir a fila em memória por um _broker_ externo (como RabbitMQ ou Redis Streams) e migrar o SQLite para PostgreSQL alterando apenas a camada de infraestrutura, além de incorporar o padrão _Bulkhead_ para limitar concorrência por canal e métricas em formato Prometheus (`/metrics`).

---

## Referências

1. SOMMERVILLE, Ian. _Engenharia de Software_. 10. ed. São Paulo: Pearson, 2018. (Capítulo sobre Reuso de Software e Arquitetura Orientada a Serviços).
2. NYGARD, Michael T. _Release It!: Design and Deploy Production-Ready Software_. 2. ed. Pragmatic Bookshelf, 2018.
3. FOWLER, Martin. _CircuitBreaker_. martinfowler.com, 2014. Disponível em: https://martinfowler.com/bliki/CircuitBreaker.html.
4. COCKBURN, Alistair. _Hexagonal Architecture (Ports and Adapters)_. 2005.
5. GAMMA, Erich et al. _Padrões de Projeto: Soluções Reutilizáveis de Software Orientado a Objetos_. Porto Alegre: Bookman, 2000.
6. FASTAPI. _FastAPI Documentation_. Disponível em: https://fastapi.tiangolo.com/.
