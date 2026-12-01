"""Configurações externas do serviço carregadas via variáveis de ambiente e YAML."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RetryConfig(BaseModel):
    """Política de retentativas por canal."""

    max_attempts: int = 3
    base_delay_ms: int = 200
    max_delay_ms: int = 3000
    jitter: bool = True


class BreakerConfig(BaseModel):
    """Parâmetros do Circuit Breaker por canal."""

    failure_threshold: int = 5
    recovery_timeout_s: int = 30
    half_open_max_calls: int = 2


class SmtpConfig(BaseModel):
    """Configurações de servidor SMTP para envio de e-mails."""

    host: str = "localhost"
    port: int = 1025
    sender: str = "no-reply@notify.local"


class FakeConfig(BaseModel):
    """Configurações de provedores simulados (para testes e demonstração)."""

    failure_rate: float = 0.0


class ChannelConfig(BaseModel):
    """Configuração individual de um canal de notificação."""

    enabled: bool = True
    provider: str = "default"
    timeout_s: float = 5.0
    smtp: SmtpConfig = Field(default_factory=SmtpConfig)
    fake: FakeConfig = Field(default_factory=FakeConfig)
    retry: RetryConfig = Field(default_factory=RetryConfig)
    breaker: BreakerConfig = Field(default_factory=BreakerConfig)


class Settings(BaseSettings):
    """Configurações globais da aplicação carregadas do ambiente (.env)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./notify.db"
    config_path: str = "config/channels.yaml"
    log_level: str = "INFO"
    admin_api_key: str = "dev-admin-key-change-me"


# Padrão Configuração Externa: altera canais ativos e políticas de resiliência sem recompilar.
def load_channels_config(config_path: str | Path) -> dict[str, ChannelConfig]:
    """Carrega e valida a configuração de canais a partir de um arquivo YAML."""
    path = Path(config_path)
    if not path.exists():
        return {}

    raw_data: Any = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    raw_channels = raw_data.get("channels", {})
    return {
        name: ChannelConfig.model_validate(cfg or {})
        for name, cfg in raw_channels.items()
    }
