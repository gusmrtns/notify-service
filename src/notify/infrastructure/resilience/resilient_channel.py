"""Decorator ResilientChannel que compõe Retry e Circuit Breaker sobre qualquer canal."""

from notify.domain.ports import NotificationChannel
from notify.infrastructure.resilience.circuit_breaker import CircuitBreaker
from notify.infrastructure.resilience.retry import RetryPolicy


# Padrão Decorator: envolve qualquer NotificationChannel adicionando Retry e Circuit Breaker
# de forma transparente, sem alterar ou duplicar código nos adaptadores de canal.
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

    @property
    def name(self) -> str:
        """Nome do canal decorado."""
        return self.inner.name

    async def send(self, recipient: str, subject: str, body: str) -> None:
        """Executa o envio composto por Retry (externo) e Circuit Breaker (interno)."""

        async def _attempt() -> None:
            await self.circuit_breaker.call(
                lambda: self.inner.send(recipient, subject, body)
            )

        await self.retry_policy.execute(_attempt)
