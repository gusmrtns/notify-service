"""Testes unitários dos adaptadores de canal, configuração YAML e registro."""

import socketserver
import threading

import httpx
import pytest

from notify.config import ChannelConfig, load_channels_config
from notify.domain.exceptions import ChannelNotFoundError, PermanentError, TransientError
from notify.infrastructure.channels.email_smtp import EmailSmtpChannel
from notify.infrastructure.channels.push_fake import FakePushChannel
from notify.infrastructure.channels.registry import ChannelRegistry, create_default_registry
from notify.infrastructure.channels.sms_fake import FakeSmsChannel
from notify.infrastructure.channels.webhook_http import WebhookHttpChannel


class _StubSmtpHandler(socketserver.StreamRequestHandler):
    """Servidor SMTP mínimo em memória para validar envio real via smtplib."""

    received_data: list[str] = []

    def handle(self) -> None:
        self.wfile.write(b"220 localhost ESMTP Stub\r\n")
        in_data = False
        chunks: list[str] = []
        while True:
            line_bytes = self.rfile.readline()
            if not line_bytes:
                break
            line = line_bytes.decode("utf-8", errors="replace")
            if in_data:
                if line.strip() == ".":
                    in_data = False
                    self.received_data.append("".join(chunks))
                    self.wfile.write(b"250 OK\r\n")
                else:
                    chunks.append(line)
                continue

            upper = line.upper()
            if upper.startswith(("EHLO", "HELO")):
                self.wfile.write(b"250-localhost\r\n250 OK\r\n")
            elif upper.startswith(("MAIL FROM", "RCPT TO")):
                self.wfile.write(b"250 OK\r\n")
            elif upper.startswith("DATA"):
                in_data = True
                self.wfile.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
            elif upper.startswith("QUIT"):
                self.wfile.write(b"221 Bye\r\n")
                break
            else:
                self.wfile.write(b"250 OK\r\n")


def test_load_channels_config_from_yaml() -> None:
    """Garante que config/channels.yaml é carregado corretamente."""
    configs = load_channels_config("config/channels.yaml")

    assert "email" in configs
    assert "webhook" in configs
    assert "sms" in configs
    assert "push" in configs
    assert configs["email"].enabled is True
    assert configs["email"].retry.max_attempts == 3


async def test_email_smtp_channel_sends_real_smtp_message() -> None:
    """Valida envio de e-mail via protocolo SMTP contra um servidor stub local."""
    _StubSmtpHandler.received_data = []
    server = socketserver.TCPServer(("127.0.0.1", 0), _StubSmtpHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        channel = EmailSmtpChannel(host="127.0.0.1", port=port, sender="noreply@test.local")
        await channel.send("aluno@exemplo.com", "Boas-vindas", "Olá Maria!")

        assert len(_StubSmtpHandler.received_data) == 1
        raw_email = _StubSmtpHandler.received_data[0]
        assert "To: aluno@exemplo.com" in raw_email
        assert "Subject: Boas-vindas" in raw_email
    finally:
        server.shutdown()
        server.server_close()


async def test_email_smtp_validation_rejects_invalid_address() -> None:
    """E-mail sem @ gera PermanentError na etapa de validação do Template Method."""
    channel = EmailSmtpChannel()
    with pytest.raises(PermanentError):
        await channel.send("endereco-invalido", "Assunto", "Corpo")


async def test_webhook_http_channel_handles_status_codes() -> None:
    """Valida sucesso (200), erro transitório (503) e erro permanente (400)."""

    def _handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "ok" in url:
            return httpx.Response(200, json={"received": True})
        if "retry" in url:
            return httpx.Response(503, text="Service Unavailable")
        return httpx.Response(400, text="Bad Request")

    transport = httpx.MockTransport(_handler)
    channel = WebhookHttpChannel(transport=transport)

    await channel.send("https://example.com/ok", "Alerta", "Corpo")

    with pytest.raises(TransientError):
        await channel.send("https://example.com/retry", "Alerta", "Corpo")

    with pytest.raises(PermanentError):
        await channel.send("https://example.com/bad", "Alerta", "Corpo")


async def test_fake_sms_and_push_channels() -> None:
    """Valida comportamento normal e falha simulada dos provedores fake."""
    sms = FakeSmsChannel(failure_rate=0.0)
    await sms.send("+5588999990000", "Código", "Seu código é 1234")
    assert len(sms.sent_messages) == 1

    sms.failure_rate = 1.0
    with pytest.raises(TransientError):
        await sms.send("+5588999990000", "Código", "Falha esperada")

    push = FakePushChannel(failure_rate=0.0)
    await push.send("device-token-1", "Aviso", "Nova nota publicada")
    assert len(push.sent_messages) == 1


def test_channel_registry_builds_enabled_channels() -> None:
    """Garante que o Registry instancia apenas canais habilitados."""
    configs = load_channels_config("config/channels.yaml")
    configs["push"] = ChannelConfig(enabled=False)

    registry: ChannelRegistry = create_default_registry(configs)
    active = registry.list_channels()

    assert "email" in active
    assert "webhook" in active
    assert "sms" in active
    assert "push" not in active

    with pytest.raises(ChannelNotFoundError):
        registry.get("push")
