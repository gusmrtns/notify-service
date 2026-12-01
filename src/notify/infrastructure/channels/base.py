"""Classe base de canais aplicando o padrão Template Method."""

import logging
from abc import ABC, abstractmethod

from notify.domain.exceptions import PermanentError

logger = logging.getLogger(__name__)


class BaseChannel(ABC):
    """Classe base abstrata para canais de notificação (Padrão Template Method)."""

    name: str

    def __init__(self, name: str) -> None:
        self.name = name

    # Padrão Template Method: define o esqueleto fixo (validar -> entregar -> registrar).
    # Subclasses implementam apenas a etapa variável _deliver().
    async def send(self, recipient: str, subject: str, body: str) -> None:
        """Executa o fluxo padrão de validação e entrega da notificação."""
        self._validate(recipient, body)
        logger.debug("Sending notification via channel=%s recipient=%s", self.name, recipient)
        await self._deliver(recipient, subject, body)
        logger.info("Notification delivered via channel=%s recipient=%s", self.name, recipient)

    def _validate(self, recipient: str, body: str) -> None:
        """Valida campos mínimos comuns a qualquer canal."""
        if not recipient or not recipient.strip():
            raise PermanentError(f"Recipient cannot be empty for channel '{self.name}'")
        if not body or not body.strip():
            raise PermanentError(f"Body cannot be empty for channel '{self.name}'")

    @abstractmethod
    async def _deliver(self, recipient: str, subject: str, body: str) -> None:
        """Entrega efetivamente a mensagem no provedor específico do canal."""
        ...
