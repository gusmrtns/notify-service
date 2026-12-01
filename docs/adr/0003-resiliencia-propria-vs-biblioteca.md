# ADR 0003: Implementação Própria de Retry e Circuit Breaker

- **Status:** Aceita
- **Data:** 2026-11-30

## Contexto

O trabalho exige pelo menos um padrão arquitetural de resiliência documentado no relatório e explicado na apresentação. Bibliotecas como `tenacity` e `pybreaker` resolvem o problema em produção, mas ocultam a máquina de estados.

## Decisão

Implementar `RetryPolicy`, `CircuitBreaker` e o decorator `ResilientChannel` diretamente no projeto com relógio injetável (`Clock`), citando bibliotecas prontas como alternativa para cenários de produção.

## Consequências

- Código enxuto, legível e determinístico para testes unitários sem `sleep` real.
- Controle explícito da composição `Retry -> CircuitBreaker -> Canal`.
