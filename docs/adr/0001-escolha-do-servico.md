# ADR 0001: Escolha do Serviço Reutilizável (`notify-service`)

- **Status:** Aceita
- **Data:** 2026-11-30

## Contexto

O Trabalho 2 da disciplina QXD0068 (Reuso de Software) exige o desenvolvimento de um artefato explicitamente voltado para reuso. Dentre as duas opções do enunciado (Opção A – Serviço reutilizável; Opção B – Framework ou biblioteca), foi escolhida a **Opção A (microsserviço REST)** pela facilidade de demonstrar reuso por integração via rede entre múltiplos consumidores independentes e por evidenciar padrões de resiliência em chamadas a provedores externos.

Para o domínio do serviço, o enunciado sugere: autenticação, envio de notificações, cálculo de frete ou recomendação.

## Decisão

Implementar o **`notify-service`**, um microsserviço REST genérico de envio de notificações multicanal (E-mail, Webhook, SMS simulado e Push simulado), utilizando:

- **Estilo de API (D2):** REST com OpenAPI/Swagger automático.
- **Resiliência (D3):** Implementação própria de Retry com backoff exponencial + Circuit Breaker + Fallback entre canais.
- **Stack (D4):** Python + FastAPI + SQLite/SQLAlchemy + Jinja2.
- **Escopo (D5):** Foco no MVP; Bulkhead e SDK cliente ficam como extensões opcionais futuras.
- **Nome e Licença (D6):** `notify-service` sob licença MIT.

## Consequências

### Positivas
- Domínio universal e fácil de entender por qualquer sistema consumidor (e-commerce, acadêmico, scripts CLI).
- Contrato pequeno e estável (`POST /v1/notifications`, `GET /v1/notifications/{id}`).
- Variabilidade clara e isolável (canais, provedores, templates e políticas de resiliência).
- Demonstração visual e direta de falhas, abertura de Circuit Breaker e Fallback em 10 minutos.

### Negativas / Trade-offs
- Não inclui envio real de SMS/Push pagos (simulados com taxa de falha configurável para viabilizar a demo offline e testes determinísticos).
- Fila em memória no MVP (sem broker externo como RabbitMQ/Kafka), mantendo a implantação simples.
