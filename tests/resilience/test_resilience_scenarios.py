"""Testes automatizados dos 4 cenários obrigatórios de resiliência (Seção 9)."""

import pytest

from notify.domain.enums import CircuitState
from notify.domain.exceptions import CircuitOpenError, PermanentError, TransientError
from notify.infrastructure.channels.base import BaseChannel
from notify.infrastructure.resilience.circuit_breaker import CircuitBreaker
from notify.infrastructure.resilience.resilient_channel import ResilientChannel
from notify.infrastructure.resilience.retry import RetryPolicy


class FakeClock:
    """Relógio injetável para testes determinísticos sem time.sleep."""

    def __init__(self, initial: float = 100.0) -> None:
        self._now = initial

    def now(self) -> float:
        """Retorna o instante simulado atual."""
        return self._now

    def advance(self, seconds: float) -> None:
        """Avança o relógio simulado."""
        self._now += seconds


class FlakyChannel(BaseChannel):
    """Canal fake programável para simular falhas transitórias e recuperação."""

    def __init__(self, name: str = "sms", failures_before_success: int = 0) -> None:
        super().__init__(name=name)
        self.failures_before_success = failures_before_success
        self.call_count = 0
        self.delivered: list[tuple[str, str, str]] = []

    async def _deliver(self, recipient: str, subject: str, body: str) -> None:
        self.call_count += 1
        if self.call_count <= self.failures_before_success:
            raise TransientError(f"Simulated outage #{self.call_count}")
        self.delivered.append((recipient, subject, body))


async def test_scenario_1_retry_resolves_transient_failures() -> None:
    """Cenário 1: provedor falha 2x e funciona na 3ª tentativa -> Retry resolve."""
    delays: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        delays.append(seconds)

    channel = FlakyChannel(name="sms", failures_before_success=2)
    retry = RetryPolicy(
        max_attempts=3,
        base_delay_ms=100,
        max_delay_ms=1000,
        jitter=False,
        sleep_fn=fake_sleep,
    )
    breaker = CircuitBreaker(channel_name="sms", failure_threshold=5, clock=FakeClock())
    resilient = ResilientChannel(inner=channel, retry_policy=retry, circuit_breaker=breaker)

    await resilient.send("+5588999990000", "Alerta", "Mensagem importante")

    assert channel.call_count == 3
    assert len(channel.delivered) == 1
    assert delays == [0.1, 0.2]  # backoff exponencial: 100ms, 200ms
    assert breaker.state == CircuitState.CLOSED


async def test_scenario_2_circuit_breaker_opens_and_fails_fast() -> None:
    """Cenário 2: provedor sempre falha -> breaker abre -> próximas chamadas falham rápido."""

    async def fake_sleep(_: float) -> None:
        return None

    channel = FlakyChannel(name="sms", failures_before_success=999)
    retry = RetryPolicy(max_attempts=3, jitter=False, sleep_fn=fake_sleep)
    breaker = CircuitBreaker(channel_name="sms", failure_threshold=3, clock=FakeClock())
    resilient = ResilientChannel(inner=channel, retry_policy=retry, circuit_breaker=breaker)

    # Na primeira chamada, Retry tenta 3x e atinge failure_threshold=3 -> breaker abre
    with pytest.raises(TransientError):
        await resilient.send("+5588999990000", "Alerta", "Msg 1")

    assert channel.call_count == 3
    assert breaker.state == CircuitState.OPEN

    # Na segunda chamada, o breaker está OPEN: deve falhar rápido sem chamar o provedor
    with pytest.raises(CircuitOpenError):
        await resilient.send("+5588999990000", "Alerta", "Msg 2")

    assert channel.call_count == 3  # Nenhuma chamada adicional ao provedor!


async def test_scenario_3_circuit_breaker_half_open_recovery() -> None:
    """Cenário 3: após recovery_timeout -> HALF_OPEN -> sucessos fecham o breaker."""
    clock = FakeClock(initial=1000.0)
    channel = FlakyChannel(name="sms", failures_before_success=2)
    breaker = CircuitBreaker(
        channel_name="sms",
        failure_threshold=2,
        recovery_timeout_s=15.0,
        half_open_max_calls=2,
        clock=clock,
    )

    # Abre o circuito com 2 falhas
    for _ in range(2):
        with pytest.raises(TransientError):
            await breaker.call(lambda: channel.send("dest", "subj", "body"))
    assert breaker.state == CircuitState.OPEN

    # Antes do timeout, continua OPEN
    clock.advance(10.0)
    assert breaker.state == CircuitState.OPEN

    # Após 15s, transita automaticamente para HALF_OPEN
    clock.advance(5.0)
    assert breaker.state == CircuitState.HALF_OPEN

    # 2 chamadas bem-sucedidas fecham o circuito (CLOSED)
    await breaker.call(lambda: channel.send("dest", "subj", "body"))
    assert breaker.state == CircuitState.HALF_OPEN  # ainda falta 1 chamada de prova

    await breaker.call(lambda: channel.send("dest", "subj", "body"))
    assert breaker.state == CircuitState.CLOSED
    assert breaker.failure_count == 0


async def test_scenario_4_fallback_delivers_when_primary_unavailable() -> None:
    """Cenário 4: canal principal indisponível (OPEN) -> fallback entrega a mensagem."""
    clock = FakeClock()
    primary = FlakyChannel(name="sms", failures_before_success=999)
    fallback = FlakyChannel(name="webhook", failures_before_success=0)

    primary_breaker = CircuitBreaker(channel_name="sms", failure_threshold=1, clock=clock)
    fallback_breaker = CircuitBreaker(channel_name="webhook", failure_threshold=3, clock=clock)

    async def no_sleep(_: float) -> None:
        return None

    primary_resilient = ResilientChannel(
        primary, RetryPolicy(max_attempts=1, sleep_fn=no_sleep), primary_breaker
    )
    fallback_resilient = ResilientChannel(
        fallback, RetryPolicy(max_attempts=2, sleep_fn=no_sleep), fallback_breaker
    )

    # Simula entrega com fallback entre canais
    delivered_via: str | None = None
    for candidate in (primary_resilient, fallback_resilient):
        try:
            await candidate.send("https://hook.local/cb", "Pedido", "Confirmado")
            delivered_via = candidate.name
            break
        except (TransientError, CircuitOpenError):
            continue

    assert delivered_via == "webhook"
    assert primary_breaker.state == CircuitState.OPEN
    assert len(fallback.delivered) == 1


async def test_permanent_error_does_not_retry_or_open_breaker() -> None:
    """Erro permanente de payload não dispara Retry nem abre o Circuit Breaker."""
    calls = 0

    async def bad_payload() -> None:
        nonlocal calls
        calls += 1
        raise PermanentError("Invalid recipient")

    async def no_sleep(_: float) -> None:
        return None

    retry = RetryPolicy(max_attempts=3, sleep_fn=no_sleep)
    breaker = CircuitBreaker(channel_name="email", failure_threshold=1, clock=FakeClock())

    with pytest.raises(PermanentError):
        await retry.execute(lambda: breaker.call(bad_payload))

    assert calls == 1
    assert breaker.state == CircuitState.CLOSED
    assert breaker.failure_count == 0
