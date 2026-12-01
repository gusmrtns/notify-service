# notify-service

Serviço reutilizável de envio de notificações multicanal com resiliência, desenvolvido como **Trabalho 2** da disciplina **QXD0068 – Reuso de Software** (Universidade Federal do Ceará – Campus Quixadá).

## Contexto Acadêmico

- **Instituição:** Universidade Federal do Ceará (UFC) – Campus Quixadá
- **Disciplina:** QXD0068 – Reuso de Software
- **Professor:** Francisco Victor da Silva Pinheiro
- **Abordagem escolhida:** Opção A – Serviço Reutilizável (Microsserviço REST)
- **Licença:** MIT

## Objetivo

Projetar e implementar um artefato de software explicitamente voltado para reuso, aplicando conceitos de SOA/Microsserviços e padrões arquiteturais de resiliência. O `notify-service` centraliza o envio de notificações para diferentes sistemas consumidores (multi-tenancy via API Key), oferecendo suporte a múltiplos canais de entrega, templates reutilizáveis e tolerância a falhas de provedores externos.

## Arquitetura

O projeto adota a **Arquitetura Hexagonal (Ports & Adapters)**, separando o núcleo de negócio da infraestrutura:

- **Domain:** entidades puras, regras de ciclo de vida e portas (interfaces) sem dependência de frameworks.
- **Application:** casos de uso e worker assíncrono para processamento em segundo plano.
- **Infrastructure:** adaptadores de canais (E-mail SMTP, Webhook HTTP e provedores simulados de SMS/Push), persistência em SQLite, renderização de templates e mecanismos de resiliência (**Retry**, **Circuit Breaker** e **Fallback**).
- **API:** interface REST versionada (`/v1`) com documentação OpenAPI/Swagger.

## Stack Tecnológica

- **Linguagem:** Python 3.12+
- **Framework Web:** FastAPI
- **Persistência:** SQLite + SQLAlchemy
- **Templates:** Jinja2
- **Qualidade e Testes:** pytest, ruff, mypy
- **Empacotamento e CI:** Docker, Docker Compose, GitHub Actions
