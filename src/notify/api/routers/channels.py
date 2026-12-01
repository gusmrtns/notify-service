"""Routers de canais e estado dos circuit breakers (/v1/channels)."""

from fastapi import APIRouter, Depends

from notify.api.dependencies import get_registry
from notify.api.schemas import ChannelStatusResponse, ChaosConfigRequest
from notify.domain.exceptions import PermanentError
from notify.infrastructure.channels.registry import ChannelRegistry
from notify.infrastructure.resilience.resilient_channel import ResilientChannel

router = APIRouter(prefix="/v1/channels", tags=["channels"])


@router.get(
    "",
    response_model=list[ChannelStatusResponse],
    summary="Lista canais disponíveis e o estado do Circuit Breaker de cada um",
)
def list_channels(
    registry: ChannelRegistry = Depends(get_registry),
) -> list[dict[str, object]]:
    """Retorna os canais habilitados e a telemetria dos seus circuit breakers."""
    return registry.get_channel_statuses()


@router.patch(
    "/{name}/chaos",
    summary="Ajusta taxa de falha simulada em canais fake (para testes e demo)",
)
def configure_channel_chaos(
    name: str,
    payload: ChaosConfigRequest,
    registry: ChannelRegistry = Depends(get_registry),
) -> dict[str, object]:
    """Permite ligar/desligar falhas em provedores fake durante a demonstração."""
    channel = registry.get(name)
    target = channel.inner if isinstance(channel, ResilientChannel) else channel
    if not hasattr(target, "failure_rate"):
        raise PermanentError(f"Channel '{name}' does not support chaos simulation")
    target.failure_rate = payload.failure_rate
    return {"channel": name, "failure_rate": payload.failure_rate}
