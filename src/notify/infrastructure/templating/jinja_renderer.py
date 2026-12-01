"""Renderizador de templates utilizando Jinja2."""

from typing import Any

from jinja2 import Environment, StrictUndefined, TemplateError

from notify.domain.exceptions import PermanentError


# Padrão Adapter: adapta a biblioteca Jinja2 para a porta TemplateRenderer do domínio.
class JinjaTemplateRenderer:
    """Renderiza templates de assunto e corpo substituindo variáveis com Jinja2."""

    def __init__(self) -> None:
        self._env = Environment(undefined=StrictUndefined, autoescape=False)

    def render(self, template_text: str, variables: dict[str, Any]) -> str:
        """Renderiza o template e converte erros de variável ausente em PermanentError."""
        try:
            template = self._env.from_string(template_text)
            return template.render(**variables)
        except TemplateError as exc:
            raise PermanentError(f"Template rendering error: {exc}") from exc
