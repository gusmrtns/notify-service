"""Implementação do padrão Circuit Breaker (CLOSED, OPEN, HALF_OPEN)."""

import time
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from notify.domain.enums import CircuitState
from notify.domain.exceptions import CircuitOpenError, PermanentError
from notify.domain.ports import Clock

T = TypeVar("T")


class MonotonicClock:
    """Relógio monotônico padrão para uso em produção."""

    def now(self) -> float:
        """Retorna o tempo monotônico atual em segundos."""
        return time.monotonic()


# Padrão de Resiliência: Circuit Breaker (Nygard / Fowler).
# Evita chamadas repetidas a um provedor indisponível (fail-fast) e testa recuperação.
class CircuitBreaker:
    """Máquina de estados CLOSED -> OPEN -> HALF_OPEN por provedor/canal."""

    def __init__(
        self,
        channel_name: str,
        failure_threshold: int = 5,
        recovery_timeout_s: float = 30.0,
        half_open_max_calls: int = 2,
        clock: Clock | None = None,
    ) -> None:
        self.channel_name = channel_name
        self.failure_threshold = max(1, failure_threshold)
        self.recovery_timeout_s = recovery_timeout_s
        self.half_open_max_calls = max(1, half_open_max_calls)
        self._clock: Clock = clock or MonotonicClock()

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at: float | None = None
        self._half_open_calls = 0
        self._half_open_successes = 0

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

    @property
    def failure_count(self) -> int:
        """Quantidade atual de falhas consecutivas registradas."""
        return self._failure_count

    def before_call(self) -> None:
        """Verifica se a chamada pode prosseguir ou falha rápido com CircuitOpenError."""
        current = self.state
        if current == CircuitState.OPEN:
            raise CircuitOpenError(self.channel_name)
        if current == CircuitState.HALF_OPEN:
            if self._half_open_calls >= self.half_open_max_calls:
                raise CircuitOpenError(
                    self.channel_name,
                    f"Circuit breaker HALF_OPEN call limit reached for '{self.channel_name}'",
                )
            self._half_open_calls += 1

    def record_success(self) -> None:
        """Registra entrega bem-sucedida e fecha o circuito se estava em HALF_OPEN."""
        if self._state == CircuitState.HALF_OPEN:
            self._half_open_successes += 1
            if self._half_open_successes >= self.half_open_max_calls:
                self._reset_to_closed()
        else:
            self._failure_count = 0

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

    async def call(self, operation: Callable[[], Awaitable[T]]) -> T:
        """Executa uma operação protegida pelo Circuit Breaker."""
        self.before_call()
        try:
            result = await operation()
        except Exception as exc:
            self.record_failure(exc)
            raise
        self.record_success()
        return result

    def status_snapshot(self) -> dict[str, Any]:
        """Retorna estado resumido para exposição em /v1/channels."""
        return {
            "state": self.state.value,
            "failure_count": self._failure_count,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout_s": self.recovery_timeout_s,
        }

    def _trip_open(self) -> None:
        self._state = CircuitState.OPEN
        self._opened_at = self._clock.now()
        self._half_open_calls = 0
        self._half_open_successes = 0

    def _reset_to_closed(self) -> None:
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at = None
        self._half_open_calls = 0
        self._half_open_successes = 0
