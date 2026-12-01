"""Registro e descoberta de canais por configuração (Factory/Registry)."""

from collections.abc import Callable
from typing import Any

from notify.config import ChannelConfig
from notify.domain.exceptions import ChannelNotFoundError
from notify.domain.ports import Clock, NotificationChannel
from notify.infrastructure.channels.email_smtp import EmailSmtpChannel
from notify.infrastructure.channels.push_fake import FakePushChannel
from notify.infrastructure.channels.sms_fake import FakeSmsChannel
from notify.infrastructure.channels.webhook_http import WebhookHttpChannel
from notify.infrastructure.resilience.circuit_breaker import CircuitBreaker
from notify.infrastructure.resilience.resilient_channel import ResilientChannel
from notify.infrastructure.resilience.retry import RetryPolicy

ChannelFactory = Callable[[ChannelConfig], NotificationChannel]


# Padrão Factory / Registry: permite adicionar novos canais registrando uma fábrica
# sem alterar o código de orquestração (princípio Open/Closed).
class ChannelRegistry:
    """Registro central de fábricas e instâncias de canais de notificação."""

    def __init__(self) -> None:
        self._factories: dict[str, ChannelFactory] = {}
        self._channels: dict[str, NotificationChannel] = {}
        self._breakers: dict[str, CircuitBreaker] = {}

    def register_factory(self, name: str, factory: ChannelFactory) -> None:
        """Registra uma função fábrica para criar um canal pelo nome."""
        self._factories[name] = factory

    def register_instance(
        self,
        channel: NotificationChannel,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        """Registra diretamente uma instância de canal já construída."""
        self._channels[channel.name] = channel
        if breaker is not None:
            self._breakers[channel.name] = breaker

    def build_from_config(
        self,
        configs: dict[str, ChannelConfig],
        with_resilience: bool = False,
        clock: Clock | None = None,
    ) -> dict[str, NotificationChannel]:
        """Instancia todos os canais habilitados no arquivo de configuração."""
        for name, cfg in configs.items():
            if not cfg.enabled:
                continue
            factory = self._factories.get(name)
            if factory is None:
                continue
            channel = factory(cfg)
            if with_resilience:
                retry = RetryPolicy(
                    max_attempts=cfg.retry.max_attempts,
                    base_delay_ms=cfg.retry.base_delay_ms,
                    max_delay_ms=cfg.retry.max_delay_ms,
                    jitter=cfg.retry.jitter,
                )
                breaker = CircuitBreaker(
                    channel_name=name,
                    failure_threshold=cfg.breaker.failure_threshold,
                    recovery_timeout_s=cfg.breaker.recovery_timeout_s,
                    half_open_max_calls=cfg.breaker.half_open_max_calls,
                    clock=clock,
                )
                self._breakers[name] = breaker
                channel = ResilientChannel(
                    inner=channel,
                    retry_policy=retry,
                    circuit_breaker=breaker,
                )
            self._channels[name] = channel
        return dict(self._channels)

    def get(self, name: str) -> NotificationChannel:
        """Obtém um canal registrado pelo nome ou lança ChannelNotFoundError."""
        channel = self._channels.get(name)
        if channel is None:
            raise ChannelNotFoundError(f"Channel '{name}' is not registered or enabled")
        return channel

    def get_breaker(self, name: str) -> CircuitBreaker | None:
        """Retorna o Circuit Breaker associado ao canal, se houver."""
        return self._breakers.get(name)

    def list_channels(self) -> dict[str, NotificationChannel]:
        """Retorna um dicionário com todos os canais ativos."""
        return dict(self._channels)

    def get_channel_statuses(self) -> list[dict[str, Any]]:
        """Retorna lista de canais ativos com o estado do Circuit Breaker."""
        statuses: list[dict[str, Any]] = []
        for name in self._channels:
            breaker = self._breakers.get(name)
            statuses.append(
                {
                    "channel": name,
                    "enabled": True,
                    "circuit_breaker": (
                        breaker.status_snapshot() if breaker is not None else None
                    ),
                }
            )
        return statuses


def create_default_registry(
    configs: dict[str, ChannelConfig],
    with_resilience: bool = False,
    clock: Clock | None = None,
) -> ChannelRegistry:
    """Cria um ChannelRegistry pré-populado com os canais padrão do serviço."""
    registry = ChannelRegistry()
    registry.register_factory(
        "email",
        lambda cfg: EmailSmtpChannel(
            host=cfg.smtp.host,
            port=cfg.smtp.port,
            sender=cfg.smtp.sender,
            timeout_s=cfg.timeout_s,
        ),
    )
    registry.register_factory(
        "webhook",
        lambda cfg: WebhookHttpChannel(timeout_s=cfg.timeout_s),
    )
    registry.register_factory(
        "sms",
        lambda cfg: FakeSmsChannel(failure_rate=cfg.fake.failure_rate),
    )
    registry.register_factory(
        "push",
        lambda cfg: FakePushChannel(failure_rate=cfg.fake.failure_rate),
    )
    registry.build_from_config(configs, with_resilience=with_resilience, clock=clock)
    return registry
