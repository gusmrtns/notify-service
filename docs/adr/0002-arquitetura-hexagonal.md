# ADR 0002: Adoção da Arquitetura Hexagonal (Ports & Adapters)

- **Status:** Aceita
- **Data:** 2026-11-30

## Contexto

O `notify-service` precisa suportar múltiplos provedores de entrega (SMTP, HTTP, fakes) e permitir a substituição de persistência (SQLite para PostgreSQL) sem impactar as regras de negócio.

## Decisão

Estruturar o código em quatro camadas (`api → application → domain ← infrastructure`), mantendo `src/notify/domain/` livre de dependências externas e utilizando `typing.Protocol` para definir portas.

## Consequências

- Isolamento completo do núcleo de negócio, verificado por teste automatizado de AST.
- Facilidade para testar casos de uso e resiliência com adaptadores em memória.
