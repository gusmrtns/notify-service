"""Política de Retry com backoff exponencial e jitter."""

import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

from notify.domain.exceptions import CircuitOpenError, PermanentError, TransientError

T = TypeVar("T")
SleepFn = Callable[[float], Awaitable[None]]


# Padrão de Resiliência: Retry com Backoff Exponencial e Jitter.
# Lida com falhas transitórias sem sobrecarregar o provedor em recuperação.
class RetryPolicy:
    """Executa operações assíncronas com retentativas exponenciais em falhas transitórias."""

    def __init__(
        self,
        max_attempts: int = 3,
        base_delay_ms: int = 200,
        max_delay_ms: int = 3000,
        jitter: bool = True,
        sleep_fn: SleepFn = asyncio.sleep,
        rng: Callable[[], float] = random.random,
    ) -> None:
        self.max_attempts = max(1, max_attempts)
        self.base_delay_ms = base_delay_ms
        self.max_delay_ms = max_delay_ms
        self.jitter = jitter
        self._sleep = sleep_fn
        self._rng = rng

    def compute_delay_s(self, attempt: int) -> float:
        """Calcula o tempo de espera em segundos para a tentativa atual (1-based)."""
        exp_ms = float(min(self.base_delay_ms * (2 ** (attempt - 1)), self.max_delay_ms))
        if self.jitter:
            # Full/half jitter para evitar thundering herd
            exp_ms = exp_ms * (0.5 + 0.5 * self._rng())
        return exp_ms / 1000.0

    async def execute(
        self,
        operation: Callable[[], Awaitable[T]],
        on_attempt: Callable[[int, Exception | None], None] | None = None,
    ) -> T:
        """Executa a operação até max_attempts quando ocorrer TransientError."""
        last_error: Exception | None = None

        for attempt in range(1, self.max_attempts + 1):
            try:
                result = await operation()
                if on_attempt is not None:
                    on_attempt(attempt, None)
                return result
            except (PermanentError, CircuitOpenError) as exc:
                if on_attempt is not None:
                    on_attempt(attempt, exc)
                raise
            except TransientError as exc:
                last_error = exc
                if on_attempt is not None:
                    on_attempt(attempt, exc)
                if attempt >= self.max_attempts:
                    raise
                delay_s = self.compute_delay_s(attempt)
                await self._sleep(delay_s)

        assert last_error is not None  # pragma: no cover
        raise last_error  # pragma: no cover
