# Roteiro da Apresentação (10 minutos)

| Tempo | Bloco | Pontos-chave |
|---|---|---|
| 0:00 – 1:00 | **Problema e Proposta** | Duplicação da lógica de notificações entre sistemas. Apresentação do `notify-service` como microsserviço REST reutilizável (Opção A). |
| 1:00 – 3:00 | **Arquitetura e Decisões** | Arquitetura Hexagonal (`domain` isolado), contrato REST versionado (`/v1`), implementação própria de Retry + Circuit Breaker + Fallback. |
| 3:00 – 5:00 | **Demo 1 – Uso Básico** | Swagger UI (`/docs`), criação de template, envio assíncrono (`202 Accepted`) e consulta de status (`SENT`). |
| 5:00 – 7:00 | **Demo 2 – Resiliência** | Execução de `scripts/chaos.py --channel sms --rate 1.0`, abertura do Circuit Breaker em `/v1/channels`, entrega automática via fallback (`FALLBACK_SENT`) e recuperação com `--rate 0.0`. |
| 7:00 – 9:00 | **Demo 3 – Reuso** | Execução de `ecommerce_demo` e `school_demo` consumindo o mesmo serviço sem alterar uma linha do servidor; visão rápida de `docs/extending.md` mostrando como plugar um novo canal. |
| 9:00 – 10:00 | **Conclusão** | Métricas de reuso (0 alterações no serviço para novos consumidores), lições aprendidas e trabalhos futuros. |
